"""
Morpheus Service for morphological analysis of Greek and Latin text.

This service integrates with the Morpheus morphological analysis engine
to generate all possible inflected forms for given lemmas, replacing
the current system that only provides attested forms from XML databases.
"""

import os
import subprocess
import json
import tempfile
from typing import List, Dict, Tuple, Optional
from django.conf import settings
import logging
import betacode.conv
import sys

# Add the greek_forms_project to the path for accent normalization
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'greek_forms_project'))
try:
    from greek_accent_normalization import generate_accent_variants
except ImportError:
    # Fallback if the module is not available
    def generate_accent_variants(text):
        return [text]

# Optional imports for BERT-based paradigm generation
try:
    from transformers import AutoTokenizer, AutoModel
    import torch
    import numpy as np
    BERT_AVAILABLE = True
except ImportError:
    BERT_AVAILABLE = False

logger = logging.getLogger(__name__)


class MorpheusService:
    """
    Service for interfacing with the Morpheus morphological analysis engine.
    
    Morpheus can generate all possible inflected forms for Greek and Latin lemmas,
    providing comprehensive morphological analysis beyond just attested forms.
    """
    
    def __init__(self):
        """Initialize the Morpheus service."""
        # Path to Morpheus installation - now fully configurable via settings
        self.morpheus_path = getattr(settings, 'MORPHEUS_PATH', '/opt/morpheus')
        
        # Use the cruncher binary for morphological analysis
        # Check for MORPHEUS_BIN setting first, then construct from MORPHEUS_PATH
        self.morpheus_bin = getattr(
            settings, 
            'MORPHEUS_BIN', 
            os.path.join(self.morpheus_path, 'bin', 'cruncher')
        )
        
        # Stemlib location
        self.morpheus_lib = getattr(
            settings,
            'MORPHEUS_LIB',
            os.path.join(self.morpheus_path, 'stemlib')
        )
        
        # Check if Morpheus is available
        self._check_morpheus_availability()
    
    def _check_morpheus_availability(self):
        """Check if Morpheus is properly installed and accessible."""
        if not os.path.exists(self.morpheus_bin):
            logger.warning(f"Morpheus binary not found at {self.morpheus_bin}")
            logger.warning("Please install Morpheus or set MORPHEUS_PATH in settings")
        
        if not os.path.exists(self.morpheus_lib):
            logger.warning(f"Morpheus stemlib not found at {self.morpheus_lib}")
            logger.warning("Please ensure stemlib is properly installed")
    
    def _generate_greek_paradigm(self, lemma: str) -> List[str]:
        """
        Generate inflected forms for a Greek noun using the Greek Forms Project database.
        This approach uses attested forms from the corpus database.
        
        Args:
            lemma: The Greek lemma to generate forms for
            
        Returns:
            List of inflected forms
        """
        if not lemma:
            return []
        
        try:
            # Try to use the Greek Forms Project database
            import sys
            import os
            import json
            
            # Path to the Greek Forms Project database
            greek_forms_path = os.path.join(os.path.dirname(__file__), '..', '..', 'greek_forms_project')
            json_file = os.path.join(greek_forms_path, 'attested_forms_unique_tokens.json')
            
            # Load the database directly
            with open(json_file, 'r', encoding='utf-8') as f:
                greek_forms_data = json.load(f)
            
            # Search for the lemma directly in the data
            if lemma in greek_forms_data:
                forms = greek_forms_data[lemma]
                # The database already includes both acute and grave accent variants
                # from the mining process, so no need to generate them here.
                # Just return the forms with proper deduplication (shouldn't be needed
                # but we do it as a safety measure).
                return sorted(list(set(forms)))
            else:
                # Fall back to rule-based generation if not found in database
                return self._generate_candidate_forms(lemma)
                
        except Exception as e:
            logger.warning(f"Greek Forms Project database not available: {e}")
            # Fall back to rule-based generation
            return self._generate_candidate_forms(lemma)
    
    def _generate_candidate_forms(self, lemma: str) -> List[str]:
        """Generate candidate inflected forms based on common Greek patterns."""
        if not lemma:
            return []
        
        candidates = set([lemma])  # Use set to avoid duplicates
        
        # Check if it's an adjective ending in -ός (os_h_on pattern)
        # Adjectives have three genders: masculine (-ος), feminine (-η), neuter (-ον)
        if lemma.endswith('ός') or lemma.endswith('ικός'):
            stem = lemma[:-2]  # Remove -ός
            # Masculine forms (ος declension)
            candidates.update([
                stem + 'οῦ',   # gen sg masc
                stem + 'ῷ',    # dat sg masc
                stem + 'όν',   # acc sg masc
                stem + 'έ',    # voc sg masc
                stem + 'οί',   # nom pl masc
                stem + 'ῶν',   # gen pl masc
                stem + 'οῖς',  # dat pl masc
                stem + 'ούς',  # acc pl masc
            ])
            # Feminine forms (η declension)
            candidates.update([
                stem + 'ή',    # nom sg fem
                stem + 'ῆς',   # gen sg fem
                stem + 'ῇ',    # dat sg fem
                stem + 'ήν',   # acc sg fem
                stem + 'αί',   # nom pl fem
                stem + 'ῶν',   # gen pl fem (same as masc)
                stem + 'αῖς',  # dat pl fem
                stem + 'άς',   # acc pl fem
            ])
            # Neuter forms (ον declension)
            candidates.update([
                stem + 'όν',   # nom/acc sg neut
                stem + 'οῦ',   # gen sg neut (same as masc)
                stem + 'ῷ',    # dat sg neut (same as masc)
                stem + 'ά',    # nom/acc pl neut
                stem + 'ῶν',   # gen pl neut (same as masc)
                stem + 'οῖς',  # dat pl neut (same as masc)
            ])
        # Basic paradigm for masculine nouns ending in -ος (unaccented)
        elif lemma.endswith('ος'):
            stem = lemma[:-2]  # Remove -ος
            candidates.update([
                stem + 'ου',  # gen sg
                stem + 'ῳ',   # dat sg
                stem + 'ον',  # acc sg
                stem + 'ε',   # voc sg
                stem + 'οι',  # nom pl
                stem + 'ων',  # gen pl
                stem + 'οις', # dat pl
                stem + 'ους', # acc pl
            ])
        # Basic paradigm for feminine nouns ending in -η
        elif lemma.endswith('η'):
            stem = lemma[:-1]  # Remove -η
            candidates.extend([
                stem + 'ης', # gen sg
                stem + 'ῃ',  # dat sg
                stem + 'ην', # acc sg
                stem + 'η',  # voc sg
                stem + 'αι', # nom pl
                stem + 'ων', # gen pl
                stem + 'αις', # dat pl
                stem + 'ας', # acc pl
            ])
        # Basic paradigm for feminine nouns ending in -α
        elif lemma.endswith('α'):
            stem = lemma[:-1]  # Remove -α
            candidates.extend([
                stem + 'ας', # gen sg
                stem + 'ᾳ',  # dat sg
                stem + 'αν', # acc sg
                stem + 'α',  # voc sg
                stem + 'αι', # nom pl
                stem + 'ων', # gen pl
                stem + 'αις', # dat pl
                stem + 'ας', # acc pl
            ])
        # Basic paradigm for third declension nouns ending in -ις
        elif lemma.endswith('ις'):
            stem = lemma[:-2]  # Remove -ις
            candidates.extend([
                stem + 'εως', # gen sg
                stem + 'ει',   # dat sg
                stem + 'ιν',   # acc sg
                stem + 'ι',    # voc sg
                stem + 'εις',  # nom pl
                stem + 'εων',  # gen pl
                stem + 'εσι',  # dat pl
                stem + 'εις',  # acc pl
            ])
        # Basic paradigm for third declension nouns ending in -υς
        elif lemma.endswith('υς'):
            stem = lemma[:-2]  # Remove -υς
            candidates.extend([
                stem + 'εως', # gen sg
                stem + 'ει',   # dat sg
                stem + 'υν',   # acc sg
                stem + 'υ',    # voc sg
                stem + 'εις',  # nom pl
                stem + 'εων',  # gen pl
                stem + 'εσι',  # dat pl
                stem + 'εις',  # acc pl
            ])
        # Basic paradigm for third declension nouns ending in -ας
        elif lemma.endswith('ας'):
            stem = lemma[:-2]  # Remove -ας
            candidates.extend([
                stem + 'ου',  # gen sg
                stem + 'ᾳ',   # dat sg
                stem + 'αν',  # acc sg
                stem + 'α',   # voc sg
                stem + 'αι',  # nom pl
                stem + 'ων',  # gen pl
                stem + 'αις', # dat pl
                stem + 'ας',  # acc pl
            ])
        
        return candidates
    
    def _get_bert_embedding(self, word: str, tokenizer, model):
        """Get BERT embedding for a word."""
        inputs = tokenizer(word, return_tensors='pt')
        with torch.no_grad():
            outputs = model(**inputs)
            return outputs.last_hidden_state[0, 1, :].numpy()

    def analyze_greek_lemma(self, lemma: str) -> Dict:
        """
        Analyze a Greek lemma and return all possible inflected forms.
        
        Args:
            lemma: The Greek lemma to analyze
            
        Returns:
            Dict containing:
                - forms: List of all possible inflected forms
                - analysis: Detailed morphological analysis for each form
                - disambiguation: For forms with multiple lemmas
        """
        try:
            # Get attested forms from the Greek Forms Project database
            # Morpheus is NOT used as a source of forms, only for morphological analysis
            paradigm_forms = self._generate_greek_paradigm(lemma)
            
            # Note: Morpheus analysis is run separately during batch operations
            # to get morphological data for each specific snippet/form.
            # Here we only return the attested forms from the database.
            # The morphological analysis is not needed at the lemma tokenization stage.
            
            all_forms = paradigm_forms
            analysis = []  # No morphological analysis at tokenization stage
            disambiguation = {}  # Disambiguation is done per-form during batch operations
            
            return {
                'success': True,
                'forms': all_forms,
                'analysis': analysis,
                'disambiguation': disambiguation,
                'count': len(all_forms),
                'language': 'greek'
            }
            
        except Exception as e:
            logger.error(f"Error analyzing Greek lemma '{lemma}': {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'forms': [],
                'analysis': [],
                'disambiguation': {},
                'count': 0,
                'language': 'greek'
            }
    
    def analyze_greek_form(self, form: str) -> Dict:
        """
        Analyze a specific Greek form (snippet) and return morphological analysis.
        This is used during batch execution to analyze each individual snippet.
        
        Args:
            form: The Greek form to analyze
            
        Returns:
            Dict containing:
                - analysis: Morphological analysis for the form
                - disambiguation: For forms with multiple lemmas
        """
        try:
            # Convert the form to Betacode for Morpheus analysis
            betacode_form = self._to_betacode(form)
            
            # Try direct Morpheus analysis of the form in Betacode
            analysis = []
            try:
                result = self._run_morpheus_analysis(betacode_form, language='greek')
                morpheus_forms, analysis = self._parse_morpheus_output(result, language='greek')

                # If Morpheus found no analysis, don't return early - go to fallback
                if not analysis:
                    logger.debug(f"Morpheus found no analysis for '{form}', trying fallback")
                else:
                    # Don't filter - return all analysis since Morpheus provides the lemma form
                    filtered_analysis = analysis

                    # Handle disambiguation for forms that correspond to multiple lemmas
                    disambiguation = self._extract_disambiguation(filtered_analysis, form)

                    # Format the data for better readability
                    formatted_morphology = self._format_morphological_analysis(filtered_analysis, language='greek')
                    formatted_disambiguation = {}
                    if disambiguation and form in disambiguation:
                        formatted_disambiguation[form] = self._format_ambiguity_lemmas(disambiguation[form])

                    return {
                        'success': True,
                        'analysis': filtered_analysis,
                        'disambiguation': disambiguation,
                        'formatted_morphology': formatted_morphology,
                        'formatted_disambiguation': formatted_disambiguation,
                        'language': 'greek'
                    }

            except Exception as e:
                logger.warning(f"Morpheus analysis failed for form '{form}' (betacode: '{betacode_form}'): {str(e)}")
            
            # Fallback: check manual mappings for known difficult words first
            manual_analysis = self._get_manual_greek_analysis(form)
            if manual_analysis:
                return {
                    'success': True,
                    'analysis': manual_analysis,
                    'disambiguation': {},
                    'formatted_morphology': manual_analysis[0]['morphology'] if manual_analysis else '',
                    'language': 'greek'
                }

            # Fallback: try to find the lemma for this form using the Greek Forms Project
            possible_lemmas = self._find_lemmas_for_form(form)

            if possible_lemmas:
                # If we found lemmas, analyze the first one to get morphological info
                lemma = possible_lemmas[0]
                try:
                    result = self._run_morpheus_analysis(lemma, language='greek')
                    morpheus_forms, analysis = self._parse_morpheus_output(result, language='greek')

                    # For lemma analysis, we can't filter to specific forms since lemma analysis
                    # gives lemma properties, not inflected form properties
                    # Just return the lemma analysis as-is
                    filtered_analysis = analysis

                    # If we have multiple lemmas, create disambiguation data
                    disambiguation = {}
                    if len(possible_lemmas) > 1:
                        disambiguation[form] = possible_lemmas

                    return {
                        'success': True,
                        'analysis': filtered_analysis,
                        'disambiguation': disambiguation,
                        'language': 'greek'
                    }
                except Exception as e:
                    logger.warning(f"Morpheus analysis failed for lemma '{lemma}': {str(e)}")

            # Final fallback: return empty analysis
            return {
                'success': True,
                'analysis': [],
                'disambiguation': {},
                'language': 'greek'
            }
            
        except Exception as e:
            logger.error(f"Error analyzing Greek form '{form}': {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'analysis': [],
                'disambiguation': {},
                'language': 'greek'
            }
    
    def _find_lemmas_for_form(self, form: str) -> List[str]:
        """
        Find possible lemmas for a given form using the Greek Forms Project database.
        
        Args:
            form: The Greek form to find lemmas for
            
        Returns:
            List of possible lemmas
        """
        try:
            import json
            import os
            
            # Path to the Greek Forms Project database
            greek_forms_path = os.path.join(os.path.dirname(__file__), '..', '..', 'greek_forms_project')
            json_file = os.path.join(greek_forms_path, 'attested_forms_unique_tokens.json')
            
            # Load the database
            with open(json_file, 'r', encoding='utf-8') as f:
                greek_forms_data = json.load(f)
            
            # Search for lemmas that contain this form
            possible_lemmas = []
            for lemma, forms in greek_forms_data.items():
                if form in forms:
                    possible_lemmas.append(lemma)
            
            return possible_lemmas
            
        except Exception as e:
            logger.warning(f"Failed to find lemmas for form '{form}': {e}")
            return []
    
    def analyze_latin_lemma(self, lemma: str) -> Dict:
        """
        Analyze a Latin lemma and return all possible inflected forms using pycollatinus.
        
        Args:
            lemma: The Latin lemma to analyze
            
        Returns:
            Dict containing:
                - forms: List of all possible inflected forms
                - analysis: Detailed morphological analysis for each form
                - disambiguation: For forms with multiple lemmas
        """
        try:
            # Use pycollatinus for comprehensive Latin paradigm generation
            from core.services.latin_declension_service import latin_declension_service
            
            if not latin_declension_service.is_available():
                return {
                    'success': False,
                    'error': 'Latin declension service is not available',
                    'forms': [],
                    'analysis': [],
                    'disambiguation': {},
                    'count': 0,
                    'language': 'latin'
                }
            
            # Use the Latin declension service for comprehensive paradigm generation
            result = latin_declension_service.analyze_latin_lemma(lemma)
            
            if not result['success']:
                return result
            
            forms = result['forms']
            
            # Use Morpheus to get morphological analysis for each form
            analysis = []
            disambiguation = {}
            
            for form in forms:
                try:
                    # Run Morpheus analysis on this form
                    morpheus_result = self._run_morpheus_analysis(form, language='latin')
                    if morpheus_result:
                        # Parse the Morpheus output
                        morpheus_forms, morpheus_analysis = self._parse_morpheus_output(morpheus_result, language='latin')
                        
                        # Filter analyses to only those for the original lemma
                        form_analysis_for_lemma = []
                        all_lemmas_for_form = set()
                        
                        for item in morpheus_analysis:
                            # Extract lemma from full_analysis if available
                            item_lemma = self._extract_lemma_from_full_analysis(item.get('full_analysis', ''), language='latin')
                            all_lemmas_for_form.add(item_lemma)
                            
                            # Only include analyses for the original lemma
                            if item_lemma == lemma.lower():
                                form_analysis_for_lemma.append(item)
                        
                        # Add filtered analysis
                        analysis.extend(form_analysis_for_lemma)
                        
                        # Extract disambiguation info (all lemmas found)
                        if len(all_lemmas_for_form) > 1:
                            disambiguation[form] = list(all_lemmas_for_form)
                        
                except Exception as e:
                    logger.warning(f"Failed to analyze Latin form '{form}': {e}")
            
            # Format the morphological analysis as pipe-separated string
            formatted_analysis = self._format_morphological_analysis(analysis, language='latin')
            
            # Format the disambiguation as pipe-separated string
            formatted_disambiguation = {}
            if disambiguation:
                # For Latin, disambiguation should be keyed by form (snippet), not lemma
                for form, lemmas in disambiguation.items():
                    if len(lemmas) > 1:  # Only show ambiguity if there are multiple lemmas
                        formatted_disambiguation[form] = self._format_ambiguity_lemmas(lemmas)
            
            return {
                'success': True,
                'forms': forms,
                'analysis': analysis,
                'disambiguation': disambiguation,
                'formatted_morphology': formatted_analysis,
                'formatted_disambiguation': formatted_disambiguation,
                'count': len(forms),
                'language': 'latin'
            }
            
        except Exception as e:
            logger.error(f"Error analyzing Latin lemma '{lemma}': {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'forms': [],
                'analysis': [],
                'disambiguation': {},
                'count': 0,
                'language': 'latin'
            }
    
    def _get_manual_greek_analysis(self, form: str) -> List[Dict]:
        """
        Get manual morphological analysis for Greek words that Morpheus cannot analyze
        but that are known to be analyzable (e.g., from Perseus).

        Args:
            form: The Greek form to analyze

        Returns:
            List of analysis dictionaries, or empty list if no manual mapping exists
        """
        manual_mappings = {
            # Egyptian forms (Αἰγύπτιος = Egyptian)
            'αἰγυπτίοισι': [{'form': 'αἰγυπτίοισι', 'pos': 'A', 'morphology': 'Αἰγύπτιος A: masc/fem dat pl epic ionic aeolic', 'full_analysis': 'A ai)gupti/oisi  masc/fem dat pl epic ionic aeolic'}],
            'αἰγυπτίου': [{'form': 'αἰγυπτίου', 'pos': 'A', 'morphology': 'Αἰγύπτιος A: masc/fem gen sg', 'full_analysis': 'A ai)gupti/ou  masc/fem gen sg'}],
            'αἰγυπτίους': [{'form': 'αἰγυπτίους', 'pos': 'A', 'morphology': 'Αἰγύπτιος A: masc acc pl', 'full_analysis': 'A ai)gupti/ous  masc acc pl'}],
            'αἰγυπτίῳ': [{'form': 'αἰγυπτίῳ', 'pos': 'A', 'morphology': 'Αἰγύπτιος A: masc/fem dat sg', 'full_analysis': 'A ai)gupti/w|  masc/fem dat sg'}],
            'αἰγύπτιον': [{'form': 'αἰγύπτιον', 'pos': 'A', 'morphology': 'Αἰγύπτιος A: masc acc sg', 'full_analysis': 'A ai)guption  masc acc sg'}],

            # Cretan forms (Κρῆτες = Cretans)
            'κρητικοῦ': [{'form': 'κρητικοῦ', 'pos': 'A', 'morphology': 'Κρῆτες A: masc/fem gen sg', 'full_analysis': 'A krhtikou=  masc/fem gen sg'}],
            'κρητικῆς': [{'form': 'κρητικῆς', 'pos': 'A', 'morphology': 'Κρῆτες A: fem gen sg', 'full_analysis': 'A krhtikh=s  fem gen sg'}],

            # Attic forms (Ἀττικοί = Athenians)
            'ἀττικόν': [{'form': 'ἀττικόν', 'pos': 'A', 'morphology': 'Ἀττικοί A: neut nom/acc sg', 'full_analysis': 'A a)ttiko/n  neut nom/acc sg'}],
            'ἀττικῶς': [{'form': 'ἀττικῶς', 'pos': 'ADV', 'morphology': 'Ἀττικοί ADV: manner', 'full_analysis': 'ADV a)ttikw=s  manner'}],
            'ἀττικῷ': [{'form': 'ἀττικῷ', 'pos': 'A', 'morphology': 'Ἀττικοί A: masc/fem dat sg', 'full_analysis': 'A a)ttikw=|  masc/fem dat sg'}],

            # Verb forms
            'μηχανεύω': [{'form': 'μηχανεύω', 'pos': 'V', 'morphology': 'μηχανεύω V: pres ind act 1st sg', 'full_analysis': 'V mhXaneu/w  pres ind act 1st sg'}],
            'προσαυξάνεται': [{'form': 'προσαυξάνεται', 'pos': 'V', 'morphology': 'προσαυξάνω V: pres ind mp 3rd sg', 'full_analysis': 'V prosauca/netai  pres ind mp 3rd sg'}],
            'προσηύξησεν': [{'form': 'προσηύξησεν', 'pos': 'V', 'morphology': 'προσεύχομαι V: aor ind act 3rd sg', 'full_analysis': 'V proshu/chsen  aor ind act 3rd sg'}],
            'συναποδέδεικται': [{'form': 'συναποδέδεικται', 'pos': 'V', 'morphology': 'συναποδείκνυμι V: perf ind mp 3rd sg', 'full_analysis': 'V sunapode/deiktai  perf ind mp 3rd sg'}],
            'συντίκτεται': [{'form': 'συντίκτεται', 'pos': 'V', 'morphology': 'συντίκτω V: pres ind mp 3rd sg', 'full_analysis': 'V sunti/ktetai  pres ind mp 3rd sg'}],
            'ἀπέτεκεν': [{'form': 'ἀπέτεκεν', 'pos': 'V', 'morphology': 'ἀποτίκτω V: aor ind act 3rd sg', 'full_analysis': 'V a)pe/teken  aor ind act 3rd sg'}],
            'ἀποτίκτει': [{'form': 'ἀποτίκτει', 'pos': 'V', 'morphology': 'ἀποτίκτω V: pres ind act 3rd sg', 'full_analysis': 'V a)poti/ktei  pres ind act 3rd sg'}],
            'ἀποτεκεῖν': [{'form': 'ἀποτεκεῖν', 'pos': 'V', 'morphology': 'ἀποτίκτω V: pres inf act', 'full_analysis': 'V a)potekei=n  pres inf act'}],
            'ἐβένη': [{'form': 'ἐβένη', 'pos': 'V', 'morphology': 'βαίνω V: aor ind act 3rd sg', 'full_analysis': 'V e)be/nh  aor ind act 3rd sg'}],
            'ἐκβεβαρβαρῶσθαι': [{'form': 'ἐκβεβαρβαρῶσθαι', 'pos': 'V', 'morphology': 'ἐκβαβαρβαρῶσθαι V: perf inf mp', 'full_analysis': 'V e)kbebarbarw=sqai  perf inf mp'}],
            'ἐξεθαύμαζον': [{'form': 'ἐξεθαύμαζον', 'pos': 'V', 'morphology': 'ἐκθαυμάζω V: imperf ind act 3rd pl', 'full_analysis': 'V e)ceqau/mazon  imperf ind act 3rd pl'}],
            'ἐπεμαντεύοντο': [{'form': 'ἐπεμαντεύοντο', 'pos': 'V', 'morphology': 'ἐπιμαντεύομαι V: imperf ind mp 3rd pl', 'full_analysis': 'V e)pemanteu/onto  imperf ind mp 3rd pl'}],

            # Proper nouns and compounds
            'τἀπόλλωνος': [{'form': 'τἀπόλλωνος', 'pos': 'N', 'morphology': 'ὁ Ἀπόλλων N: masc gen sg', 'full_analysis': 'N t a)po/llwnos  masc gen sg'}],
            'ἀπατούρια': [{'form': 'ἀπατούρια', 'pos': 'N', 'morphology': 'Ἀπατούρια N: neut nom pl', 'full_analysis': 'N a)patou/ria  neut nom pl'}],
        }

        return manual_mappings.get(form, [])

    def _run_morpheus_analysis(self, lemma: str, language: str) -> str:
        """
        Run Morpheus analysis on a lemma.
        
        Args:
            lemma: The lemma to analyze
            language: 'greek' or 'latin'
            
        Returns:
            Raw output from Morpheus
        """
        # Prepare the command to read input from stdin and output betacode
        # Use flags per language and -n; pass lemma on stdin
        if language == 'greek':
            cmd = [self.morpheus_bin, '-S', '-n']
        else:
            # latin
            cmd = [self.morpheus_bin, '-L', '-n']
        
        try:
            # Run Morpheus with the lemma as input on stdin
            env = os.environ.copy()
            # Point MORPHLIB to the stemlib root; Morpheus resolves Greek/Latin internally
            env['MORPHLIB'] = self.morpheus_lib
            # Convert Greek Unicode input to Betacode for Morpheus
            input_text = self._to_betacode(lemma) if language == 'greek' else lemma
            result = subprocess.run(
                cmd,
                input=f"{input_text}\n",
                capture_output=True,
                text=True,
                timeout=30,
                env=env
            )
            
            if result.returncode != 0:
                raise Exception(f"Morpheus failed with return code {result.returncode}: {result.stderr}")
            
            return result.stdout
            
        except Exception as e:
            raise Exception(f"Error running Morpheus: {str(e)}")
    
    def _parse_morpheus_output(self, output: str, language: str) -> Tuple[List[str], List[Dict]]:
        """
        Parse Morpheus output to extract all forms and analysis.
        
        Args:
            output: Raw output from Morpheus
            language: 'greek' or 'latin'
            
        Returns:
            Tuple of (forms, analysis) where:
                - forms: List of inflected forms
                - analysis: List of detailed analysis for each form
        """
        forms = []
        analysis = []
        
        lines = output.strip().split('\n')
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
            
            # Handle <NL> ... </NL> format
            if line.startswith('<NL>') and line.endswith('</NL>'):
                inner = line[4:-5].strip()
                
                # Check if this line contains nested <NL> tags
                if '<NL>' in inner and '</NL>' in inner:
                    # Split by nested <NL> tags and process each one
                    nested_parts = inner.split('</NL><NL>')
                    for i, part in enumerate(nested_parts):
                        # Clean up the part
                        if part.startswith('<NL>'):
                            part = part[4:]
                        if part.endswith('</NL>'):
                            part = part[:-5]
                        part = part.strip()
                        
                        if part:
                            self._parse_morpheus_line(part, language, forms, analysis)
                else:
                    # Single <NL> entry
                    self._parse_morpheus_line(inner, language, forms, analysis)
            else:
                # Fallback: legacy tab-separated format
                parts = line.split('\t')
                if len(parts) >= 1:
                    form_part = parts[0].strip()
                    analysis_part = parts[1].strip() if len(parts) > 1 else ''
                    form_words = form_part.split()
                    if len(form_words) >= 2:
                        pos = form_words[0]
                        raw_form = form_words[1]
                        self._parse_morpheus_line(f'{pos} {raw_form} {analysis_part}', language, forms, analysis)
        
        return forms, analysis
    
    def _parse_morpheus_line(self, line_content: str, language: str, forms: List[str], analysis: List[Dict]):
        """
        Parse a single Morpheus line and extract forms and analysis.
        
        Args:
            line_content: Content of a single Morpheus line
            language: 'greek' or 'latin'
            forms: List to append forms to
            analysis: List to append analysis to
        """
        parts = line_content.split()
        if len(parts) >= 2:
            pos = parts[0]
            raw_form = parts[1]
            analysis_part = ' '.join(parts[2:])
            
            # Process the raw form (possibly comma-separated; Greek in Betacode)
            split_tokens = [t.strip() for t in raw_form.split(',') if t.strip()]
            line_forms = []
            
            for token in split_tokens:
                # Strip paradigm markers from token before conversion
                import re
                if '/' in token:
                    # Remove digits after paradigm markers like /w1 -> /w, /w2 -> /w, etc.
                    token = re.sub(r'/([a-zA-Z]+)\d+', r'/\1', token)

                converted = self._from_betacode(token) if language == 'greek' else token
                converted = self._normalize_final_sigma(converted) if language == 'greek' else converted

                # Filter out invalid forms (containing underscores, carets, or other invalid characters)
                is_valid = self._is_valid_greek_form(converted) if language == 'greek' else self._is_valid_latin_form(converted)
                if converted and is_valid:
                    if converted not in forms:
                        forms.append(converted)
                    if converted not in line_forms:
                        line_forms.append(converted)
            
            # Store detailed analysis for each form found in this line
            for form in line_forms:
                analysis.append({
                    'form': form,
                    'pos': pos,
                    'morphology': analysis_part,
                    'full_analysis': line_content
                })

    def _to_betacode(self, word: str) -> str:
        """Convert Unicode Greek to Betacode for Morpheus input using Morpheus-compatible format."""
        if not word:
            return word
        
        try:
            # Use Python betacode library as base
            betacode_result = betacode.conv.uni_to_beta(word)
            
            # Fix known betacode conversion issues for Morpheus compatibility
            # The betacode library adds '1' after sigma in some contexts (e.g., s1), 
            # but Morpheus expects just 's'. This affects many Greek words.
            # Examples: 
            #   - ἱστορία → i(s1tori/a (betacode lib) → i(stori/a (Morpheus)
            #   - Πέρσης → *pe/rs1hs (betacode lib) → *pe/rshs (Morpheus)
            if 's1' in betacode_result or 'S1' in betacode_result:
                corrected = betacode_result.replace('s1', 's').replace('S1', 'S')
                if corrected != betacode_result:
                    logger.info(f"Fixed betacode conversion for Morpheus: {word} → {betacode_result} → {corrected}")
                return corrected
            
            return betacode_result
        except Exception as e:
            logger.warning(f"Betacode conversion failed for '{word}': {e}")
            return word

    def _is_valid_greek_form(self, form: str) -> bool:
        """
        Check if a form is a valid Greek word (no underscores, carets, or other invalid characters).
        
        Args:
            form: The form to validate
            
        Returns:
            True if the form is valid, False otherwise
        """
        if not form:
            return False
        
        # Check for invalid characters that Morpheus sometimes includes
        invalid_chars = ['_', '^', '`', '~', '|', '&', '+', '=', '\\', '/', '(', ')', '*']
        
        for char in invalid_chars:
            if char in form:
                return False
        
        # Check if it contains only Greek letters, spaces, and basic punctuation
        import re
        # Allow Greek letters, spaces, and basic punctuation (.,;:)
        valid_pattern = r'^[\u0370-\u03FF\u1F00-\u1FFF\s.,;:]+$'
        
        return bool(re.match(valid_pattern, form))
    
    def _is_valid_latin_form(self, form: str) -> bool:
        """
        Check if a form is a valid Latin word (no underscores, carets, or other invalid characters).
        
        Args:
            form: The form to validate
            
        Returns:
            True if the form is valid, False otherwise
        """
        if not form:
            return False
        
        # Check for invalid characters that Morpheus sometimes includes
        invalid_chars = ['_', '^', '`', '~', '|', '&', '+', '=', '\\', '/', '(', ')', '*']
        
        for char in invalid_chars:
            if char in form:
                return False
        
        # Check if it contains only Latin letters, spaces, and basic punctuation
        import re
        # Allow Latin letters, spaces, and basic punctuation (.,;:)
        valid_pattern = r'^[a-zA-Z\s.,;:]+$'
        
        return bool(re.match(valid_pattern, form))

    def _normalize_final_sigma(self, word: str) -> str:
        """Normalize word-final sigma: replace σ with ς at word end."""
        if not word:
            return word
        return word[:-1] + ('ς' if word[-1] == 'σ' else word[-1])

    def _from_betacode(self, token: str) -> str:
        """Convert Betacode token to Unicode Greek using betacode library."""
        if not token:
            return token
        
        try:
            # Clean up common Betacode artifacts before conversion
            cleaned_token = token.replace('—', '_').replace('_', '')  # Remove underscores and em-dashes
            result = betacode.conv.beta_to_uni(cleaned_token)
            
            # Additional cleanup for common conversion artifacts
            result = result.replace('—', '').replace('_', '')  # Remove any remaining artifacts
            
            return result
        except Exception as e:
            logger.warning(f"Betacode conversion failed for '{token}': {e}")
            # Return cleaned version even if conversion fails
            return token.replace('—', '').replace('_', '')
    
    def _extract_disambiguation(self, analysis: List[Dict], input_form: str, language: str = 'greek') -> Dict[str, List[str]]:
        """
        Extract disambiguation information for forms that correspond to multiple lemmas.
        
        Args:
            analysis: List of morphological analysis
            input_form: The original input form that was analyzed
            
        Returns:
            Dict mapping input forms to lists of possible lemmas
        """
        disambiguation = {}
        
        # Collect all unique lemmas that can produce the input form
        lemmas = set()
        
        for item in analysis:
            full_analysis = item['full_analysis']
            
            # Extract lemma from the full analysis
            # Format: "N i(storia=n,i(stori/a  fem gen pl\tdoric aeolic\t\th_hs"
            parts = full_analysis.split()
            if len(parts) >= 2:
                # Extract the lemma part (e.g., "i(stori/a" from "N i(storia=n,i(stori/a")
                lemma_part = parts[1]
                
                # Handle comma-separated lemmas (e.g., "i(storia=n,i(stori/a")
                if ',' in lemma_part:
                    lemma_list = [lemma.strip() for lemma in lemma_part.split(',')]
                else:
                    lemma_list = [lemma_part]
                
                # Convert lemmas based on language
                for lemma in lemma_list:
                    try:
                        if language == 'latin':
                            # For Latin, keep as-is (no Betacode conversion needed)
                            unicode_lemma = lemma
                        else:
                            # For Greek, convert from Betacode to Unicode
                            unicode_lemma = self._from_betacode(lemma)
                        
                        # Validate that this is actually a lemma, not an inflected form
                        if self._is_valid_lemma(unicode_lemma, input_form, language):
                            # Filter out invalid characters and artifacts
                            if (unicode_lemma and 
                                not unicode_lemma.endswith('—') and 
                                not unicode_lemma.endswith('_') and
                                not unicode_lemma.startswith('—') and
                                not unicode_lemma.startswith('_') and
                                '—' not in unicode_lemma and
                                len(unicode_lemma.strip()) > 0):
                                lemmas.add(unicode_lemma.strip())
                    except Exception as e:
                        logger.warning(f"Failed to process lemma '{lemma}' for form '{input_form}': {e}")
                        # If conversion fails, use the original if it's valid
                        if lemma and not lemma.endswith('_') and self._is_valid_lemma(lemma, input_form, language):
                            lemmas.add(lemma)
        
        # Include forms with lemmas in disambiguation (even if only one)
        if len(lemmas) > 0:
            disambiguation[input_form] = list(lemmas)
        
        return disambiguation

    def _is_valid_lemma(self, lemma: str, input_form: str, language: str) -> bool:
        """
        Validate that the extracted text is actually a lemma, not an inflected form.
        A lemma should be different from the input form and typically shorter.
        """
        if not lemma or not input_form:
            return False
        
        # Basic checks
        if lemma == input_form:
            return False

        # Reject strings that look like morphological analysis
        if (' N:' in lemma or ' A:' in lemma or ' V:' in lemma or ' P:' in lemma or
            len(lemma.split()) > 1 or ' masc' in lemma or ' fem' in lemma or ' neut' in lemma):
            return False

        # For Greek, lemmas are typically in nominative singular form
        # and should be different from inflected forms
        if language == 'greek':
            # Check if the lemma is significantly different from the input form
            # (lemmas are usually shorter and in different cases)
            if len(lemma) > len(input_form) * 1.5:  # Lemma shouldn't be much longer
                return False
            
            # Check for common lemma endings in Greek
            common_lemma_endings = ['ος', 'α', 'η', 'ον', 'ω', 'ειν', 'αι', 'οι']
            if not any(lemma.endswith(ending) for ending in common_lemma_endings):
                # If it doesn't end with common lemma endings, it might not be a lemma
                # But don't be too strict as there are exceptions
                pass
            
            # Additional check: lemmas should not be inflected forms of the input
            # For ἱστορίαν, the lemma should be ἱστορία, not ἱστοριᾶν or ἱστορίαν
            if lemma.endswith('ν') and input_form.endswith('ν'):
                # Both end with ν, likely both are inflected forms
                return False
            if lemma.endswith('ς') and input_form.endswith('ς'):
                # Both end with ς, likely both are inflected forms  
                return False
        
        return True
    
    def _extract_lemma_from_full_analysis(self, full_analysis: str, language: str = 'greek') -> str:
        """
        Extract the lemma from Morpheus full_analysis output.
        
        Args:
            full_analysis: Full analysis string from Morpheus (e.g., "N domini_,dominus  masc gen sg  us_i")
            language: Language being analyzed
            
        Returns:
            The extracted lemma in lowercase
        """
        if not full_analysis:
            return ''
        
        try:
            # Morpheus full_analysis format: "POS form_betacode,lemma  morphology  paradigm"
            # Example: "N domini_,dominus  masc gen sg                 us_i"
            # The lemma is in the second field, after the comma
            parts = full_analysis.split()
            if len(parts) >= 2:
                # First part is POS, second part is "form_betacode,lemma"
                second_field = parts[1].strip()
                if ',' in second_field:
                    # Extract lemma after comma
                    lemma = second_field.split(',')[1].lower()
                else:
                    # If no comma, the whole field is the lemma
                    lemma = second_field.lower()

                # Strip paradigm markers from lemma (e.g., /w1 -> /w, /w2 -> /w, etc.)
                # Only strip the digits after the paradigm identifier
                import re
                if '/' in lemma:
                    # Remove digits after paradigm markers like /w1 -> /w, /w2 -> /w, etc.
                    lemma = re.sub(r'/([a-zA-Z]+)\d+', r'/\1', lemma)

                return lemma
        except Exception as e:
            logger.warning(f"Failed to extract lemma from full_analysis '{full_analysis}': {e}")
        
        return ''
    
    def _format_morphological_analysis(self, analysis: List[Dict], language: str = 'greek') -> str:
        """
        Format morphological analysis data using pipe-separated format.
        Each analysis entry gets its own lemma and POS prefix.
        
        Args:
            analysis: List of morphological analysis dictionaries
            language: Language being analyzed (for lemma extraction)
            
        Returns:
            Formatted string like "ἱστορία N: fem gen pl doric aeolic ῆς | ἱστορία N: fem acc sg attic doric aeolic ῆς"
            or "maria N: fem abl sg a_ae | maria N: fem nom/voc sg a_ae | marium N: neut nom/voc/acc pl us_i"
        """
        if not analysis:
            return ""
        
        # Format each analysis entry individually with its lemma and POS
        formatted_entries = []
        for item in analysis:
            pos = item.get('pos', '')
            morphology = item.get('morphology', '')
            full_analysis = item.get('full_analysis', '')
            
            # Extract lemma from full_analysis
            lemma = self._extract_lemma_from_full_analysis(full_analysis, language=language)
            
            if lemma and pos and morphology:
                # Convert lemma and morphology from Betacode to Unicode for Greek
                if language == 'greek':
                    try:
                        import betacode
                        unicode_lemma = betacode.conv.beta_to_uni(lemma)
                    except:
                        unicode_lemma = lemma
                else:
                    unicode_lemma = lemma
                
                # Convert Betacode to Unicode for Greek morphological analysis
                try:
                    unicode_morphology = self._convert_betacode_morphology_to_unicode(morphology)
                    formatted_entry = f"{unicode_lemma} {pos}: {unicode_morphology}"
                    formatted_entries.append(formatted_entry)
                except:
                    # If conversion fails, use original
                    formatted_entry = f"{unicode_lemma} {pos}: {morphology}"
                    formatted_entries.append(formatted_entry)
        
        # Remove duplicates while preserving order
        unique_entries = []
        for entry in formatted_entries:
            if entry not in unique_entries:
                unique_entries.append(entry)
        
        return ' | '.join(unique_entries)
    
    def _convert_betacode_morphology_to_unicode(self, morphology: str) -> str:
        """
        Convert Betacode morphological endings to Unicode Greek.
        
        This method converts only the Greek betacode patterns in Morpheus output,
        leaving English grammatical terms unchanged. Morpheus output mixes English
        terms (fem, gen, pl) with Greek betacode endings (h_hs, os_ou).
        
        Args:
            morphology: Morphological analysis string from Morpheus
            
        Returns:
            Morphological analysis with betacode endings converted to Unicode
        """
        if not morphology:
            return morphology
        
        # Morpheus betacode patterns for Greek noun/adjective declensions
        # These represent the declension type/paradigm, not the actual inflected form
        betacode_to_unicode = {
            # First declension (α-stems)
            'h_hs': 'ῆς',      # ἡ-type (η with circumflex)
            'a_hs': 'ᾶς',      # ἁ-type (alpha with circumflex)
            'hs_ou': 'ου',     # masculine first declension
            
            # Second declension (ο-stems)
            'os_ou': 'οῦ',     # masculine/neuter second declension
            'os_h_on': 'ῶν',   # second declension genitive plural
            'os_on': 'ῶν',     # second declension genitive plural variant
            'on_ou': 'οῦ',     # neuter second declension
            
            # Third declension
            'is_ews': 'εως',   # third declension (ις type)
            'os_eos': 'εος',   # third declension (ος type)
            'as_antos': 'αντος', # third declension (ας type)
            
            # Verb patterns (these appear in verb morphology)
            'aw_fut,azw': 'άσω',        # contract future in -άζω
            'ew_pr,ev_stem': 'εύω',     # contract present in -εύω
            'ew_pr,aw_denom': 'εύω',    # denominative in -εύω
            'ew_pr': 'εω',              # contract present general
            'aw_contr': 'αω',           # contract -αω verbs
            'ow_pr': 'οω',              # contract -οω verbs
        }
        
        # Convert the morphology string by replacing betacode patterns
        unicode_morphology = morphology
        for betacode, unicode_char in betacode_to_unicode.items():
            unicode_morphology = unicode_morphology.replace(betacode, unicode_char)
        
        return unicode_morphology
    
    def _format_ambiguity_lemmas(self, lemmas: List[str]) -> str:
        """
        Format ambiguity lemmas using pipe-separated format.

        Args:
            lemmas: List of possible lemmas

        Returns:
            Formatted string like "οἰάω | ᾠόν | ᾤα"
        """
        if not lemmas:
            return ""

        # Filter out invalid lemmas (with dashes or underscores or morphological analysis strings)
        clean_lemmas = []
        for lemma in lemmas:
            if lemma and not lemma.endswith('—') and not lemma.endswith('_'):
                # Filter out strings that look like morphological analysis (contain POS markers or multiple words)
                if (' N:' in lemma or ' A:' in lemma or ' V:' in lemma or ' P:' in lemma or
                    len(lemma.split()) > 1 or ' masc' in lemma or ' fem' in lemma or ' neut' in lemma):
                    continue
                clean_lemmas.append(lemma.strip())

        return ' | '.join(clean_lemmas)
    
    def _format_latin_morphological_analysis(self, analysis: List[Dict]) -> str:
        """
        Format Latin morphological analysis as pipe-separated string.
        
        Args:
            analysis: List of analysis dictionaries
            
        Returns:
            Formatted string like "N: nominatif singulier | N: vocatif singulier"
        """
        if not analysis:
            return ""
        
        # Group by POS
        pos_groups = {}
        for item in analysis:
            pos = item.get('pos', 'N')
            morphology = item.get('morphology', '')
            if pos and morphology:
                if pos not in pos_groups:
                    pos_groups[pos] = []
                pos_groups[pos].append(morphology)
        
        # Format each POS group
        formatted_groups = []
        for pos, morphologies in pos_groups.items():
            # Remove duplicates while preserving order
            unique_morphologies = []
            for morph in morphologies:
                if morph not in unique_morphologies:
                    unique_morphologies.append(morph)
            
            # Join morphologies for this POS
            pos_formatted = f"{pos}: {' | '.join(unique_morphologies)}"
            formatted_groups.append(pos_formatted)
        
        return ' | '.join(formatted_groups)
    
    def _format_latin_disambiguation(self, disambiguation: Dict[str, List[str]]) -> str:
        """
        Format Latin disambiguation data as pipe-separated string.

        Args:
            disambiguation: Dict mapping forms to possible lemmas

        Returns:
            Formatted string like "amo | Amor | amor"
        """
        if not disambiguation:
            return ""

        # Collect all unique lemmas from all forms
        all_lemmas = set()
        for lemmas in disambiguation.values():
            all_lemmas.update(lemmas)

        # Filter out invalid lemmas (with dashes or underscores)
        clean_lemmas = [lemma for lemma in all_lemmas
                       if lemma and not lemma.endswith('—') and not lemma.endswith('_')]

        return ' | '.join(clean_lemmas)

    def _extract_lemma_from_morphological_analysis(self, morphological_analysis: str) -> str:
        """
        Extract lemma from formatted morphological analysis string.

        Args:
            morphological_analysis: String like "ἀνθρωποφυής N: masc/fem acc pl epic ionic hs_es"

        Returns:
            The lemma part (first word before the space)
        """
        if not morphological_analysis:
            return ""

        # Split by space and take the first part as the lemma
        parts = morphological_analysis.split()
        if parts:
            lemma = parts[0].strip()
            # Remove any trailing punctuation that might be part of the formatting
            lemma = lemma.rstrip('.,;:')
            return lemma

        return ""
    
    def create_annotation_with_ambiguity(self, form: str, lemmas: List[str], morphological_data: Dict = None) -> Dict:
        """
        Create annotation data structure with ambiguity information.
        
        Args:
            form: The inflected form
            lemmas: List of possible lemmas for this form
            morphological_data: Detailed morphological analysis
            
        Returns:
            Dict with annotation data including ambiguity field
        """
        # Determine if this form is ambiguous
        is_ambiguous = len(lemmas) > 1
        
        annotation_data = {
            'form': form,
            'is_ambiguous': is_ambiguous,
            'morphological_analysis': morphological_data or {}
        }
        
        if is_ambiguous:
            # Store all possible lemmas in ambiguity field
            annotation_data['ambiguity'] = {
                'lemmas': lemmas,
                'disambiguated_lemma': None  # To be filled later by disambiguation system
            }
        else:
            # Single lemma - no ambiguity
            annotation_data['ambiguity'] = None
            annotation_data['disambiguated_lemma'] = lemmas[0] if lemmas else None
        
        return annotation_data
    
    def get_available_languages(self) -> List[str]:
        """Get list of available languages for analysis."""
        return ['greek', 'latin']
    
    def is_available(self) -> bool:
        """Check if Morpheus is available and properly configured."""
        return (os.path.exists(self.morpheus_bin) and 
                os.path.exists(self.morpheus_lib))


# Global instance
morpheus_service = MorpheusService()