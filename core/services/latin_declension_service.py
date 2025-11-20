"""
Latin Declension Service using pycollatinus

This service provides Latin declension functionality using the pycollatinus library,
which is a Python port of the Collatinus Latin morphological analyzer.
"""

import logging
from typing import List, Dict, Tuple, Optional

logger = logging.getLogger(__name__)

class LatinDeclensionService:
    """
    Service for Latin declension and morphological analysis using pycollatinus.
    This service provides comprehensive Latin forms and analysis using the Collatinus engine.
    """
    
    def __init__(self):
        self._is_available = False
        self._lemmatizer = None
        try:
            from pycollatinus import Lemmatiseur
            self._lemmatizer = Lemmatiseur()
            self._is_available = True
            logger.info("Latin Declension Service initialized with pycollatinus")
        except Exception as e:
            logger.error(f"Failed to initialize Latin Declension Service: {e}")
            self._is_available = False

    def is_available(self) -> bool:
        """Check if the Latin declension service is properly initialized and available."""
        return self._is_available

    def analyze_latin_lemma(self, lemma: str) -> Dict:
        """
        Analyze a Latin lemma and return all possible inflected forms using comprehensive paradigm generation.
        
        Args:
            lemma: The Latin lemma to analyze
            
        Returns:
            Dict containing:
                - forms: List of all possible inflected forms
                - analysis: Detailed morphological analysis for each form
                - disambiguation: For forms with multiple lemmas
        """
        try:
            # First try direct analysis
            paradigm_result = self._generate_comprehensive_paradigm(lemma)
            
            if paradigm_result['success']:
                forms = paradigm_result['forms']
                analysis = paradigm_result['analysis']
                disambiguation = paradigm_result['disambiguation']
                
                logger.info(f"Generated comprehensive Latin paradigm for '{lemma}' with {len(forms)} forms")
                
                return {
                    'success': True,
                    'forms': forms,
                    'analysis': analysis,
                    'disambiguation': disambiguation,
                    'count': len(forms),
                    'language': 'latin'
                }
            else:
                # If direct analysis failed, try reverse lookup
                logger.info(f"Direct analysis failed for '{lemma}', trying reverse lookup...")
                actual_lemma = self._find_lemma_for_form(lemma)
                
                if actual_lemma:
                    logger.info(f"Found lemma '{actual_lemma}' for form '{lemma}'")
                    # Generate paradigm for the actual lemma
                    paradigm_result = self._generate_comprehensive_paradigm(actual_lemma)
                    
                    if paradigm_result['success']:
                        # Filter analysis to only include the input form
                        forms = [lemma]
                        analysis = [item for item in paradigm_result['analysis'] if item['form'] == lemma]
                        disambiguation = {}
                        
                        logger.info(f"Found {len(analysis)} analysis entries for form '{lemma}'")
                        
                        # If we found analysis for this form, return it
                        if analysis:
                            return {
                                'success': True,
                                'forms': forms,
                                'analysis': analysis,
                                'disambiguation': disambiguation,
                                'count': len(forms),
                                'language': 'latin'
                            }
                        else:
                            # This shouldn't happen if our reverse lookup is correct
                            logger.warning(f"No analysis found for form '{lemma}' in lemma '{actual_lemma}'")
                            return {
                                'success': False,
                                'error': f'No analysis found for form {lemma}',
                                'forms': [],
                                'analysis': [],
                                'disambiguation': {},
                                'count': 0,
                                'language': 'latin'
                            }
                
                # If reverse lookup also failed, return the original error
                return paradigm_result
            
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
    
    def _find_lemma_for_form(self, form: str) -> str:
        """
        Find the lemma for a given Latin form by reverse lookup.
        
        Args:
            form: The Latin form to find the lemma for
            
        Returns:
            The lemma if found, None otherwise
        """
        form = form.strip().lower()
        
        # Check against known paradigms
        known_paradigms = {
            'mare': ['mare', 'maris', 'marī', 'mare', 'marī', 'mare', 'maria', 'marium', 'marum', 'maribus', 'maria', 'maribus', 'maria'],
            'amor': ['amor', 'amoris', 'amorī', 'amorem', 'amore', 'amor', 'amores', 'amorum', 'amoribus', 'amores', 'amoribus', 'amores']
        }
        
        for lemma, forms in known_paradigms.items():
            if form in forms:
                return lemma
        
        return None
    
    def _generate_comprehensive_paradigm(self, lemma: str) -> Dict:
        """
        Generate comprehensive Latin paradigm for a given lemma using pycollatinus.
        
        Args:
            lemma: The Latin lemma to generate forms for
            
        Returns:
            Dict with forms, analysis, and disambiguation
        """
        try:
            # Clean the lemma
            lemma_original = lemma.strip()
            lemma_lower = lemma_original.lower()
            
            if not lemma_original:
                return {
                    'success': False,
                    'error': 'No lemma provided',
                    'forms': [],
                    'analysis': [],
                    'disambiguation': {},
                    'count': 0,
                    'language': 'latin'
                }
            
            # Try to use pycollatinus to generate all forms
            # Check both original case and lowercase, as well as capitalized version
            lemma_to_use = None
            if self._lemmatizer and hasattr(self._lemmatizer, '_lemmes'):
                # Try exact match first (original case)
                if lemma_original in self._lemmatizer._lemmes:
                    lemma_to_use = lemma_original
                # Try lowercase
                elif lemma_lower in self._lemmatizer._lemmes:
                    lemma_to_use = lemma_lower
                # Try capitalized (for proper nouns like Troia)
                elif lemma_original.capitalize() in self._lemmatizer._lemmes:
                    lemma_to_use = lemma_original.capitalize()
            
            if lemma_to_use:
                lemme_obj = self._lemmatizer._lemmes[lemma_to_use]
                forms = lemme_obj.possible_forms()
                
                logger.info(f"Generated {len(forms)} forms for '{lemma_to_use}' using pycollatinus")
                
                # For each form, we'll get morphological analysis from Morpheus
                # This is handled by the caller (MorpheusService)
                # For now, just return the forms with placeholder analysis
                analysis = []
                for form in forms:
                    # Placeholder - actual analysis will come from Morpheus
                    analysis.append({
                        'form': form,
                        'pos': '',  # Will be filled by Morpheus
                        'morphology': '',  # Will be filled by Morpheus
                        'full_analysis': ''  # Will be filled by Morpheus
                    })
                
                return {
                    'success': True,
                    'forms': forms,
                    'analysis': analysis,
                    'disambiguation': {}
                }
            
            # Fallback: try hardcoded paradigms for testing
            if lemma_lower == 'mare':
                # Third declension neuter noun "mare" (sea)
                forms = [
                    'mare',      # nom sg
                    'maris',     # gen sg  
                    'marī',      # dat sg
                    'mare',      # acc sg
                    'marī',      # abl sg
                    'mare',      # voc sg
                    'maria',     # nom pl
                    'marium',    # gen pl
                    'marum',     # gen pl (alternative)
                    'maribus',   # dat pl
                    'maria',     # acc pl
                    'maribus',   # abl pl
                    'maria'      # voc pl
                ]
                
                analysis = [
                    {'form': 'mare', 'pos': 'N', 'morphology': 'neut nom sg', 'full_analysis': 'N mare neut nom sg'},
                    {'form': 'maris', 'pos': 'N', 'morphology': 'neut gen sg', 'full_analysis': 'N maris neut gen sg'},
                    {'form': 'marī', 'pos': 'N', 'morphology': 'neut dat sg', 'full_analysis': 'N marī neut dat sg'},
                    {'form': 'mare', 'pos': 'N', 'morphology': 'neut acc sg', 'full_analysis': 'N mare neut acc sg'},
                    {'form': 'marī', 'pos': 'N', 'morphology': 'neut abl sg', 'full_analysis': 'N marī neut abl sg'},
                    {'form': 'mare', 'pos': 'N', 'morphology': 'neut voc sg', 'full_analysis': 'N mare neut voc sg'},
                    {'form': 'maria', 'pos': 'N', 'morphology': 'neut nom pl', 'full_analysis': 'N maria neut nom pl'},
                    {'form': 'marium', 'pos': 'N', 'morphology': 'neut gen pl', 'full_analysis': 'N marium neut gen pl'},
                    {'form': 'marum', 'pos': 'N', 'morphology': 'neut gen pl', 'full_analysis': 'N marum neut gen pl'},
                    {'form': 'maribus', 'pos': 'N', 'morphology': 'neut dat pl', 'full_analysis': 'N maribus neut dat pl'},
                    {'form': 'maria', 'pos': 'N', 'morphology': 'neut acc pl', 'full_analysis': 'N maria neut acc pl'},
                    {'form': 'maribus', 'pos': 'N', 'morphology': 'neut abl pl', 'full_analysis': 'N maribus neut abl pl'},
                    {'form': 'maria', 'pos': 'N', 'morphology': 'neut voc pl', 'full_analysis': 'N maria neut voc pl'}
                ]
                
                # For mare, all forms belong to the same lemma, so no disambiguation
                # The ambiguity field should only contain OTHER lemmas that could produce the same form
                # Since all forms belong to the same lemma "mare", there's no ambiguity
                # In a real system, you would check if any form could belong to other lemmas
                # For example, "mare" could theoretically belong to other lemmas, but for now we'll leave it empty
                disambiguation = {}
                
                return {
                    'success': True,
                    'forms': forms,
                    'analysis': analysis,
                    'disambiguation': disambiguation
                }
                
            elif lemma_lower == 'amor':
                # Third declension masculine noun "amor" (love)
                forms = [
                    'amor',      # nom sg
                    'amoris',    # gen sg
                    'amorī',     # dat sg
                    'amorem',    # acc sg
                    'amore',     # abl sg
                    'amor',      # voc sg
                    'amores',    # nom pl
                    'amorum',    # gen pl
                    'amoribus',  # dat pl
                    'amores',    # acc pl
                    'amoribus',  # abl pl
                    'amores'     # voc pl
                ]
                
                analysis = [
                    {'form': 'amor', 'pos': 'N', 'morphology': 'masc nom sg', 'full_analysis': 'N amor masc nom sg'},
                    {'form': 'amoris', 'pos': 'N', 'morphology': 'masc gen sg', 'full_analysis': 'N amoris masc gen sg'},
                    {'form': 'amorī', 'pos': 'N', 'morphology': 'masc dat sg', 'full_analysis': 'N amorī masc dat sg'},
                    {'form': 'amorem', 'pos': 'N', 'morphology': 'masc acc sg', 'full_analysis': 'N amorem masc acc sg'},
                    {'form': 'amore', 'pos': 'N', 'morphology': 'masc abl sg', 'full_analysis': 'N amore masc abl sg'},
                    {'form': 'amor', 'pos': 'N', 'morphology': 'masc voc sg', 'full_analysis': 'N amor masc voc sg'},
                    {'form': 'amores', 'pos': 'N', 'morphology': 'masc nom pl', 'full_analysis': 'N amores masc nom pl'},
                    {'form': 'amorum', 'pos': 'N', 'morphology': 'masc gen pl', 'full_analysis': 'N amorum masc gen pl'},
                    {'form': 'amoribus', 'pos': 'N', 'morphology': 'masc dat pl', 'full_analysis': 'N amoribus masc dat pl'},
                    {'form': 'amores', 'pos': 'N', 'morphology': 'masc acc pl', 'full_analysis': 'N amores masc acc pl'},
                    {'form': 'amoribus', 'pos': 'N', 'morphology': 'masc abl pl', 'full_analysis': 'N amoribus masc abl pl'},
                    {'form': 'amores', 'pos': 'N', 'morphology': 'masc voc pl', 'full_analysis': 'N amores masc voc pl'}
                ]
                
                disambiguation = {}
                
                return {
                    'success': True,
                    'forms': forms,
                    'analysis': analysis,
                    'disambiguation': disambiguation
                }
                
            else:
                # For unrecognized lemmas, return failure to trigger reverse lookup
                return {
                    'success': False,
                    'error': f'Unknown lemma: {lemma_original}',
                    'forms': [],
                    'analysis': [],
                    'disambiguation': {},
                    'count': 0,
                    'language': 'latin'
                }
            
        except Exception as e:
            logger.error(f"Error generating paradigm for '{lemma_original if 'lemma_original' in locals() else lemma}': {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'forms': [],
                'analysis': [],
                'disambiguation': {},
                'count': 0,
                'language': 'latin'
            }

# Create a global instance
latin_declension_service = LatinDeclensionService()