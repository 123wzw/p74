"""
Sequence Analyzer Module
Analyzes DNA sequences for basic properties: GC content, melting temperature,
molecular weight, and validity checks.
"""

from typing import Dict, List, Optional
from dataclasses import dataclass, field
from Bio.Seq import Seq
from Bio.SeqUtils import GC, molecular_weight, MeltingTemp
import json


@dataclass
class SequenceAnalysis:
    sequence_id: str
    sequence: str
    length: int
    gc_content: float
    melting_temp: float
    molecular_weight: float
    is_valid: bool
    issues: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "sequence_id": self.sequence_id,
            "length": self.length,
            "gc_content": self.gc_content,
            "melting_temp": self.melting_temp,
            "molecular_weight": self.molecular_weight,
            "is_valid": self.is_valid,
            "issues": self.issues,
        }


class SequenceAnalyzer:
    """Analyzes DNA sequences for basic properties."""

    VALID_BASES = set("ATGCN")

    def __init__(self):
        self._results: List[SequenceAnalysis] = []

    def analyze(self, sequence: str, sequence_id: str = "unknown") -> SequenceAnalysis:
        """
        Analyze a single DNA sequence.

        Args:
            sequence: DNA sequence string
            sequence_id: Identifier for the sequence

        Returns:
            SequenceAnalysis with computed properties
        """
        sequence = sequence.upper().strip()
        issues = []

        if not sequence:
            issues.append("Empty sequence")
            return SequenceAnalysis(
                sequence_id=sequence_id,
                sequence=sequence,
                length=0,
                gc_content=0,
                melting_temp=0,
                molecular_weight=0,
                is_valid=False,
                issues=issues
            )

        valid_count = sum(1 for base in sequence if base in self.VALID_BASES)
        if valid_count < len(sequence):
            invalid_bases = set(sequence) - self.VALID_BASES
            issues.append(f"Invalid characters found: {', '.join(invalid_bases)}")

        if 'N' in sequence:
            issues.append("Sequence contains ambiguous bases (N)")

        seq_obj = Seq(sequence)

        gc = float(GC(seq_obj))

        try:
            mw = molecular_weight(seq_obj)
        except Exception:
            mw = 0
            issues.append("Could not calculate molecular weight")

        try:
            tm = MeltingTemp.Tm_GC(sequence=sequence)
        except Exception:
            tm = 0
            issues.append("Could not calculate melting temperature")

        if gc < 30:
            issues.append("GC content below 30%")
        elif gc > 70:
            issues.append("GC content above 70%")

        if tm > 0 and tm < 50:
            issues.append("Melting temperature below 50°C")
        elif tm > 90:
            issues.append("Melting temperature above 90°C")

        is_valid = len(issues) == 0

        return SequenceAnalysis(
            sequence_id=sequence_id,
            sequence=sequence,
            length=len(sequence),
            gc_content=gc,
            melting_temp=tm,
            molecular_weight=mw,
            is_valid=is_valid,
            issues=issues
        )

    def analyze_batch(self, sequences: Dict[str, str]) -> List[SequenceAnalysis]:
        """
        Analyze multiple sequences.

        Args:
            sequences: Dict mapping sequence_id to sequence string

        Returns:
            List of SequenceAnalysis objects
        """
        self._results = []
        for seq_id, seq in sequences.items():
            result = self.analyze(seq, seq_id)
            self._results.append(result)
        return self._results

    def check_repeats(self, sequence: str, min_length: int = 4) -> List[Dict]:
        """
        Check for repeated sequences.

        Args:
            sequence: DNA sequence string
            min_length: Minimum repeat length to detect

        Returns:
            List of dicts with repeat information
        """
        sequence = sequence.upper()
        repeats = []

        for length in range(min_length, min(20, len(sequence) // 2) + 1):
            for i in range(len(sequence) - length * 2 + 1):
                pattern = sequence[i:i + length]
                rest = sequence[i + length:]

                next_pos = rest.find(pattern)
                if next_pos >= 0:
                    repeats.append({
                        "pattern": pattern,
                        "length": length,
                        "first_position": i + 1,
                        "second_position": i + length + next_pos + 1,
                    })

        return repeats

    def check_hairpins(self, sequence: str, stem_length: int = 5, loop_length: int = 4) -> List[Dict]:
        """
        Check for potential hairpin structures.

        Args:
            sequence: DNA sequence string
            stem_length: Stem length to check
            loop_length: Loop length between stem and complement

        Returns:
            List of potential hairpin structures
        """
        sequence = sequence.upper()
        hairpins = []

        for i in range(len(sequence) - 2 * stem_length - loop_length + 1):
            stem1 = sequence[i:i + stem_length]
            stem2_start = i + stem_length + loop_length
            stem2 = sequence[stem2_start:stem2_start + stem_length]

            complement = str(Seq(stem1).reverse_complement())
            matches = sum(1 for a, b in zip(stem2, complement) if a == b)

            if matches >= stem_length * 0.7:
                hairpins.append({
                    "position": i + 1,
                    "stem1": stem1,
                    "stem2": stem2,
                    "loop": sequence[i + stem_length:stem2_start],
                    "matches": f"{matches}/{stem_length}",
                    "score": matches / stem_length
                })

        return sorted(hairpins, key=lambda h: h["score"], reverse=True)

    def generate_report(self, results: List[SequenceAnalysis], output_format: str = "text") -> str:
        """
        Generate a report from analysis results.

        Args:
            results: List of SequenceAnalysis objects
            output_format: "text" or "json"

        Returns:
            Report string
        """
        if output_format == "json":
            return json.dumps(
                {
                    "total_sequences": len(results),
                    "valid_sequences": sum(1 for r in results if r.is_valid),
                    "results": [r.to_dict() for r in results],
                },
                indent=2,
                ensure_ascii=False,
            )
        else:
            lines = []
            lines.append("=" * 60)
            lines.append("SEQUENCE ANALYSIS REPORT")
            lines.append("=" * 60)
            lines.append(f"Total sequences: {len(results)}")
            lines.append(f"Valid sequences: {sum(1 for r in results if r.is_valid)}")
            lines.append(f"Invalid sequences: {sum(1 for r in results if not r.is_valid)}")
            lines.append("")

            for result in results:
                status = "✓ VALID" if result.is_valid else "✗ ISSUES"
                lines.append(f"[{status}] {result.sequence_id}")
                lines.append(f"    Length: {result.length} bp")
                lines.append(f"    GC Content: {result.gc_content:.1f}%")
                lines.append(f"    Tm: {result.melting_temp:.1f}°C")
                lines.append(f"    MW: {result.molecular_weight:.1f} Da")

                if result.issues:
                    lines.append("    Issues:")
                    for issue in result.issues:
                        lines.append(f"      - {issue}")
                lines.append("")

            return "\n".join(lines)


def analyze_sequence(sequence: str, sequence_id: str = "unknown") -> SequenceAnalysis:
    """Convenience function to analyze a single sequence."""
    analyzer = SequenceAnalyzer()
    return analyzer.analyze(sequence, sequence_id)


def analyze_sequences(sequences: Dict[str, str]) -> List[SequenceAnalysis]:
    """Convenience function for batch analysis."""
    analyzer = SequenceAnalyzer()
    return analyzer.analyze_batch(sequences)
