"""
Enzyme Checker Module
Detects restriction enzyme site conflicts in DNA sequences.
Supports batch validation and report generation.
"""

from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from Bio import SeqIO
from Bio.Seq import Seq
import re
import json


@dataclass
class EnzymeInfo:
    name: str
    recognition_seq: str
    cut_site: str = ""
    methyl_sensitive: bool = False
    description: str = ""


@dataclass
class SiteHit:
    enzyme: str
    position: int
    strand: str
    sequence: str
    context: str


@dataclass
class SequenceResult:
    sequence_id: str
    sequence_length: int
    total_sites: int
    sites: List[SiteHit] = field(default_factory=list)
    has_conflict: bool = False
    conflict_details: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "sequence_id": self.sequence_id,
            "sequence_length": self.sequence_length,
            "total_sites": self.total_sites,
            "has_conflict": self.has_conflict,
            "conflict_details": self.conflict_details,
            "sites": [
                {
                    "enzyme": s.enzyme,
                    "position": s.position,
                    "strand": s.strand,
                    "sequence": s.sequence,
                    "context": s.context,
                }
                for s in self.sites
            ],
        }


COMMON_ENZYMES = {
    "EcoRI": EnzymeInfo("EcoRI", "GAATTC", "G^AATTC", False, "E. coli restriction enzyme"),
    "BamHI": EnzymeInfo("BamHI", "GGATCC", "G^GATCC", False, "Bacillus amyloliquefaciens"),
    "HindIII": EnzymeInfo("HindIII", "AAGCTT", "A^AGCTT", False, "Haemophilus influenzae"),
    "XhoI": EnzymeInfo("XhoI", "CTCGAG", "C^TCGAG", False, "Xanthomonas holcicola"),
    "NcoI": EnzymeInfo("NcoI", "CCATGG", "C^CATGG", False, "Nocardia corallina"),
    "NotI": EnzymeInfo("NotI", "GCGGCCGC", "GC^GGCCGC", False, "Nocardia otitidis"),
    "XbaI": EnzymeInfo("XbaI", "TCTAGA", "T^CTAGA", True, "Xanthomonas badrii"),
    "SpeI": EnzymeInfo("SpeI", "ACTAGT", "A^CTAGT", True, "Sphaerotilus natans"),
    "PstI": EnzymeInfo("PstI", "CTGCAG", "CTGCA^G", False, "Providencia stuartii"),
    "SacI": EnzymeInfo("SacI", "GAGCTC", "GAGCT^C", False, "Streptomyces achromogenes"),
    "KpnI": EnzymeInfo("KpnI", "GGTACC", "GGTAC^C", False, "Klebsiella pneumoniae"),
    "SmaI": EnzymeInfo("SmaI", "CCCGGG", "CCC^GGG", False, "Serratia marcescens"),
    "SalI": EnzymeInfo("SalI", "GTCGAC", "G^TCGAC", False, "Streptomyces albus"),
    "ApaI": EnzymeInfo("ApaI", "GGGCCC", "GGGCC^C", False, "Acetobacter pasteurianus"),
    "BglII": EnzymeInfo("BglII", "AGATCT", "A^GATCT", False, "Bacillus globigii"),
    "NdeI": EnzymeInfo("NdeI", "CATATG", "CA^TATG", False, "Neisseria denitrificans"),
    "BsaI": EnzymeInfo("BsaI", "GGTCTC", "GGTCTC^", False, "Bacillus stearothermophilus"),
    "BsmBI": EnzymeInfo("BsmBI", "CGTCTC", "CGTCTC^", False, "Bacillus stearothermophilus"),
    "SphI": EnzymeInfo("SphI", "GCATGC", "GCATG^C", False, "Streptomyces phaeochromogenes"),
    "NheI": EnzymeInfo("NheI", "GCTAGC", "G^CTAGC", False, "Neisseria mucosa"),
}


class EnzymeChecker:
    """Checks DNA sequences for restriction enzyme site conflicts."""

    def __init__(self, enzymes: Optional[Dict[str, EnzymeInfo]] = None):
        self.enzymes = enzymes or COMMON_ENZYMES

    def check_sequence(
        self,
        sequence: str,
        sequence_id: str = "unknown",
        enzymes_to_check: Optional[List[str]] = None,
        forbidden_sites: Optional[List[str]] = None,
        context_length: int = 10,
    ) -> SequenceResult:
        """
        Check a DNA sequence for restriction enzyme sites.

        Args:
            sequence: DNA sequence string
            sequence_id: Identifier for the sequence
            enzymes_to_check: List of enzyme names to check (default: all)
            forbidden_sites: List of enzyme names that should NOT appear
            context_length: Number of bases to show around each hit

        Returns:
            SequenceResult with all found sites and conflicts
        """
        sequence = sequence.upper().replace("U", "T")
        result = SequenceResult(
            sequence_id=sequence_id,
            sequence_length=len(sequence),
        )

        enzymes = self.enzymes
        if enzymes_to_check:
            enzymes = {k: v for k, v in self.enzymes.items() if k in enzymes_to_check}

        for enzyme_name, enzyme_info in enzymes.items():
            pattern = enzyme_info.recognition_seq
            for match in re.finditer(pattern, sequence):
                pos = match.start() + 1
                context_start = max(0, pos - context_length - 1)
                context_end = min(len(sequence), pos + len(pattern) + context_length - 1)

                site = SiteHit(
                    enzyme=enzyme_name,
                    position=pos,
                    strand="+",
                    sequence=match.group(),
                    context=sequence[context_start:context_end],
                )
                result.sites.append(site)

            rev_pattern = str(Seq(pattern).reverse_complement())
            if rev_pattern != pattern:
                for match in re.finditer(rev_pattern, sequence):
                    pos = match.start() + 1
                    context_start = max(0, pos - context_length - 1)
                    context_end = min(len(sequence), pos + len(pattern) + context_length - 1)

                    site = SiteHit(
                        enzyme=enzyme_name,
                        position=pos,
                        strand="-",
                        sequence=match.group(),
                        context=sequence[context_start:context_end],
                    )
                    result.sites.append(site)

        result.total_sites = len(result.sites)

        if forbidden_sites:
            for site in result.sites:
                if site.enzyme in forbidden_sites:
                    result.has_conflict = True
                    result.conflict_details.append(
                        f"Forbidden site {site.enzyme} found at position {site.position} ({site.strand} strand)"
                    )

        result.sites.sort(key=lambda s: s.position)

        return result

    def batch_check(
        self,
        sequences: Dict[str, str],
        enzymes_to_check: Optional[List[str]] = None,
        forbidden_sites: Optional[List[str]] = None,
    ) -> List[SequenceResult]:
        """
        Check multiple sequences in batch.

        Args:
            sequences: Dict mapping sequence_id to sequence string
            enzymes_to_check: List of enzyme names to check
            forbidden_sites: List of enzyme names that should NOT appear

        Returns:
            List of SequenceResult objects
        """
        results = []
        for seq_id, seq in sequences.items():
            result = self.check_sequence(
                sequence=seq,
                sequence_id=seq_id,
                enzymes_to_check=enzymes_to_check,
                forbidden_sites=forbidden_sites,
            )
            results.append(result)
        return results

    def check_from_fasta(
        self,
        fasta_path: str,
        enzymes_to_check: Optional[List[str]] = None,
        forbidden_sites: Optional[List[str]] = None,
    ) -> List[SequenceResult]:
        """
        Check sequences from a FASTA file.

        Args:
            fasta_path: Path to FASTA file
            enzymes_to_check: List of enzyme names to check
            forbidden_sites: List of forbidden enzyme names

        Returns:
            List of SequenceResult objects
        """
        sequences = {}
        for record in SeqIO.parse(fasta_path, "fasta"):
            sequences[record.id] = str(record.seq)

        return self.batch_check(sequences, enzymes_to_check, forbidden_sites)

    def generate_report(
        self,
        results: List[SequenceResult],
        output_format: str = "text",
    ) -> str:
        """
        Generate a report from batch check results.

        Args:
            results: List of SequenceResult objects
            output_format: "text", "json", or "html"

        Returns:
            Report string
        """
        if output_format == "json":
            return json.dumps(
                {
                    "total_sequences": len(results),
                    "total_conflicts": sum(1 for r in results if r.has_conflict),
                    "results": [r.to_dict() for r in results],
                },
                indent=2,
                ensure_ascii=False,
            )

        elif output_format == "html":
            return self._generate_html_report(results)

        else:
            return self._generate_text_report(results)

    def _generate_text_report(self, results: List[SequenceResult]) -> str:
        """Generate a plain text report."""
        lines = []
        lines.append("=" * 70)
        lines.append("RESTRICTION ENZYME SITE CONFLICT REPORT")
        lines.append("=" * 70)
        lines.append(f"Total sequences checked: {len(results)}")
        lines.append(f"Sequences with conflicts: {sum(1 for r in results if r.has_conflict)}")
        lines.append(f"Total sites found: {sum(r.total_sites for r in results)}")
        lines.append("")

        for result in results:
            status = "✗ CONFLICT" if result.has_conflict else "✓ OK"
            lines.append(f"[{status}] {result.sequence_id}")
            lines.append(f"    Length: {result.sequence_length} bp | Sites: {result.total_sites}")

            if result.conflict_details:
                for detail in result.conflict_details:
                    lines.append(f"    ⚠ {detail}")

            if result.sites:
                enzyme_counts = {}
                for site in result.sites:
                    enzyme_counts[site.enzyme] = enzyme_counts.get(site.enzyme, 0) + 1

                for enzyme, count in sorted(enzyme_counts.items()):
                    lines.append(f"    {enzyme}: {count} site(s)")

            lines.append("")

        lines.append("=" * 70)
        lines.append("SITE DETAILS")
        lines.append("=" * 70)

        for result in results:
            if result.sites:
                lines.append(f"\n{result.sequence_id}:")
                for site in result.sites:
                    lines.append(
                        f"  {site.enzyme:8s} @ {site.position:6d} ({site.strand} strand)  "
                        f"{site.sequence}"
                    )
                    lines.append(f"    Context: ...{site.context}...")

        return "\n".join(lines)

    def _generate_html_report(self, results: List[SequenceResult]) -> str:
        """Generate an HTML report."""
        html_parts = []
        html_parts.append("""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>Restriction Enzyme Site Conflict Report</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 20px; }
        h1 { color: #333; }
        .summary { background: #f5f5f5; padding: 15px; border-radius: 8px; margin-bottom: 20px; }
        .sequence-result { border: 1px solid #ddd; border-radius: 8px; margin: 10px 0; padding: 15px; }
        .conflict { background: #fff3cd; border-color: #ffc107; }
        .ok { background: #d4edda; border-color: #28a745; }
        .site-table { width: 100%; border-collapse: collapse; margin-top: 10px; }
        .site-table th, .site-table td { border: 1px solid #ddd; padding: 8px; text-align: left; }
        .site-table th { background: #f8f9fa; }
        .context { font-family: monospace; color: #666; }
        .badge { display: inline-block; padding: 4px 10px; border-radius: 12px; font-size: 12px; }
        .badge-conflict { background: #dc3545; color: white; }
        .badge-ok { background: #28a745; color: white; }
    </style>
</head>
<body>
""")
        html_parts.append("<h1>Restriction Enzyme Site Conflict Report</h1>")
        html_parts.append(f"""
<div class="summary">
    <p><strong>Total sequences checked:</strong> {len(results)}</p>
    <p><strong>Sequences with conflicts:</strong> {sum(1 for r in results if r.has_conflict)}</p>
    <p><strong>Total sites found:</strong> {sum(r.total_sites for r in results)}</p>
</div>
""")

        for result in results:
            status_class = "conflict" if result.has_conflict else "ok"
            badge_class = "badge-conflict" if result.has_conflict else "badge-ok"
            status_text = "CONFLICT" if result.has_conflict else "OK"

            html_parts.append(f"""
<div class="sequence-result {status_class}">
    <h3>{result.sequence_id} <span class="badge {badge_class}">{status_text}</span></h3>
    <p>Length: {result.sequence_length} bp | Sites found: {result.total_sites}</p>
""")

            if result.conflict_details:
                html_parts.append("<div class='conflicts'><strong>Conflicts:</strong><ul>")
                for detail in result.conflict_details:
                    html_parts.append(f"<li>{detail}</li>")
                html_parts.append("</ul></div>")

            if result.sites:
                html_parts.append("""
<table class="site-table">
    <tr><th>Enzyme</th><th>Position</th><th>Strand</th><th>Sequence</th><th>Context</th></tr>
""")
                for site in result.sites:
                    html_parts.append(f"""
<tr>
    <td>{site.enzyme}</td>
    <td>{site.position}</td>
    <td>{site.strand}</td>
    <td>{site.sequence}</td>
    <td class="context">...{site.context}...</td>
</tr>
""")
                html_parts.append("</table>")

            html_parts.append("</div>")

        html_parts.append("</body></html>")
        return "\n".join(html_parts)

    def get_available_enzymes(self) -> List[str]:
        """Get list of available enzyme names."""
        return list(self.enzymes.keys())

    def get_enzyme_info(self, enzyme_name: str) -> Optional[EnzymeInfo]:
        """Get information about a specific enzyme."""
        return self.enzymes.get(enzyme_name)


def check_enzymes(
    sequence: str,
    sequence_id: str = "unknown",
    enzymes_to_check: Optional[List[str]] = None,
    forbidden_sites: Optional[List[str]] = None,
) -> SequenceResult:
    """Convenience function to check a single sequence."""
    checker = EnzymeChecker()
    return checker.check_sequence(sequence, sequence_id, enzymes_to_check, forbidden_sites)


def batch_check_enzymes(
    sequences: Dict[str, str],
    enzymes_to_check: Optional[List[str]] = None,
    forbidden_sites: Optional[List[str]] = None,
) -> List[SequenceResult]:
    """Convenience function for batch checking."""
    checker = EnzymeChecker()
    return checker.batch_check(sequences, enzymes_to_check, forbidden_sites)
