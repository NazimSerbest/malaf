import csv
from collections import defaultdict
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from core.models import PS


def normalize(text: str) -> str:
	if text is None:
		return ""
	return " ".join(text.split()).strip()


class Command(BaseCommand):
	help = "Import PS.source values from a CSV with columns Author,Title,Source; mapping by (Author, Title)."

	def add_arguments(self, parser):
		parser.add_argument(
			"csv_path",
			help="Path to CSV file containing columns: Author,Title,Source",
			type=str,
		)

	def handle(self, *args, **options):
		csv_path = Path(options["csv_path"]).expanduser()
		if not csv_path.exists():
			raise CommandError(f"CSV file not found: {csv_path}")

		mapping = {}
		collisions = defaultdict(list)

		with csv_path.open("r", encoding="utf-8") as f:
			reader = csv.DictReader(f)
			missing_cols = {c for c in ("Author", "Title", "Source") if c not in (reader.fieldnames or [])}
			if missing_cols:
				raise CommandError(f"CSV missing columns: {', '.join(sorted(missing_cols))}")

			for i, row in enumerate(reader, start=2):
				author = normalize(row.get("Author"))
				title = normalize(row.get("Title"))
				source = normalize(row.get("Source"))
				key = (author, title)
				if key in mapping and mapping[key] != source:
					collisions[key].append((mapping[key], source, i))
				else:
					mapping[key] = source

		if collisions:
			self.stderr.write("Detected conflicting source values for some (Author, Title) keys:")
			for (author, title), entries in collisions.items():
				self.stderr.write(f" - {author} | {title}: {[e[0] for e in entries]}")
			self.stderr.write("Proceeding by using the first encountered value for each conflicting key.")

		updated_count = 0
		skipped_missing = 0
		unchanged = 0

		with transaction.atomic():
			for (author, title), source in mapping.items():
				qs = PS.objects.filter(author=author, title=title)
				if not qs.exists():
					skipped_missing += 1
					continue
				# Bulk update for this pair
				for obj in qs.only("id", "source"):
					if normalize(obj.source) == source:
						unchanged += 1
						continue
					qs.filter(pk=obj.pk).update(source=source)
					updated_count += 1

		self.stdout.write(
			f"Done. Updated {updated_count} PS rows; unchanged {unchanged}; author-title not found {skipped_missing}."
		)


