"""
SynBio CLI - Command Line Tool for Synthetic Biology
Provides batch validation of restriction enzyme site conflicts,
sequence analysis, and report generation.
"""

import click
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich import box
import json
import os
import sys

from src.enzyme_checker import EnzymeChecker, COMMON_ENZYMES
from src.sequence_analyzer import SequenceAnalyzer

console = Console()


@click.group()
@click.version_option(version='1.0.0', prog_name='synbio-cli')
def cli():
    """SynBio CLI - 合成生物学命令行工具"""
    pass


@cli.command()
@click.argument('input_file', type=click.Path(exists=True))
@click.option('--enzymes', '-e', multiple=True, help='要检查的酶名称 (可多次指定)')
@click.option('--forbidden', '-f', multiple=True, help='禁止出现的酶名称')
@click.option('--output', '-o', type=click.Path(), help='输出报告文件路径')
@click.option('--format', 'output_format', type=click.Choice(['text', 'json', 'html']), default='text', help='报告格式')
@click.option('--context-length', '-c', type=int, default=10, help='显示的上下文碱基数')
def check(input_file, enzymes, forbidden, output, output_format, context_length):
    """检查 DNA 序列中的限制性酶切位点冲突

    INPUT_FILE: FASTA 格式的序列文件
    """
    console.print(Panel.fit(
        "[bold cyan]SynBio CLI - 酶切位点检查[/bold cyan]\n"
        f"输入文件: {input_file}",
        border_style="cyan"
    ))

    checker = EnzymeChecker()
    analyzer = SequenceAnalyzer()

    enzymes_to_check = list(enzymes) if enzymes else None
    forbidden_sites = list(forbidden) if forbidden else None

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        progress.add_task("正在分析序列...", total=None)

        try:
            results = checker.check_from_fasta(
                fasta_path=input_file,
                enzymes_to_check=enzymes_to_check,
                forbidden_sites=forbidden_sites,
            )
        except Exception as e:
            console.print(f"[bold red]错误: {e}[/bold red]")
            sys.exit(1)

    display_results(results)

    report = checker.generate_report(results, output_format=output_format)

    if output:
        with open(output, 'w', encoding='utf-8') as f:
            f.write(report)
        console.print(f"\n[green]报告已保存到: {output}[/green]")
    else:
        if output_format == 'json':
            console.print("\n[bold]JSON 报告:[/bold]")
            console.print(report)

    total_conflicts = sum(1 for r in results if r.has_conflict)
    if total_conflicts > 0:
        console.print(f"\n[yellow]⚠ 发现 {total_conflicts} 个序列存在冲突[/yellow]")
        sys.exit(1)
    else:
        console.print(f"\n[green]✓ 所有序列检查通过[/green]")


@cli.command()
@click.argument('input_file', type=click.Path(exists=True))
@click.option('--output', '-o', type=click.Path(), help='输出报告文件路径')
@click.option('--format', 'output_format', type=click.Choice(['text', 'json']), default='text', help='报告格式')
def analyze(input_file, output, output_format):
    """分析 DNA 序列的基本特性

    INPUT_FILE: FASTA 格式的序列文件
    """
    console.print(Panel.fit(
        "[bold cyan]SynBio CLI - 序列分析[/bold cyan]\n"
        f"输入文件: {input_file}",
        border_style="cyan"
    ))

    analyzer = SequenceAnalyzer()

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        progress.add_task("正在分析序列...", total=None)

        try:
            from Bio import SeqIO
            sequences = {}
            for record in SeqIO.parse(input_file, "fasta"):
                sequences[record.id] = str(record.seq)
        except Exception as e:
            console.print(f"[bold red]错误: {e}[/bold red]")
            sys.exit(1)

    results = analyzer.analyze_batch(sequences)

    table = Table(title="序列分析结果", box=box.ROUNDED)
    table.add_column("序列ID", style="cyan", no_wrap=True)
    table.add_column("长度", justify="right")
    table.add_column("GC含量", justify="right")
    table.add_column("Tm (°C)", justify="right")
    table.add_column("分子重量", justify="right")
    table.add_column("状态", justify="center")

    for result in results:
        status = "[green]✓[/green]" if result.is_valid else "[red]✗[/red]"
        table.add_row(
            result.sequence_id,
            str(result.length),
            f"{result.gc_content:.1f}%",
            f"{result.melting_temp:.1f}",
            f"{result.molecular_weight:.1f} Da",
            status
        )

    console.print(table)

    if output:
        report = analyzer.generate_report(results, output_format=output_format)
        with open(output, 'w', encoding='utf-8') as f:
            f.write(report)
        console.print(f"\n[green]报告已保存到: {output}[/green]")


@cli.command()
@click.argument('sequence')
@click.option('--enzymes', '-e', multiple=True, help='要检查的酶名称')
@click.option('--forbidden', '-f', multiple=True, help='禁止出现的酶名称')
def seqcheck(sequence, enzymes, forbidden):
    """检查单个序列的酶切位点

    SEQUENCE: DNA 序列字符串
    """
    checker = EnzymeChecker()

    enzymes_to_check = list(enzymes) if enzymes else None
    forbidden_sites = list(forbidden) if forbidden else None

    result = checker.check_sequence(
        sequence=sequence,
        sequence_id="input_sequence",
        enzymes_to_check=enzymes_to_check,
        forbidden_sites=forbidden_sites,
    )

    display_single_result(result)


@cli.command()
@click.option('--detail', '-d', is_flag=True, help='显示详细信息')
def list_enzymes(detail):
    """列出支持的限制性内切酶"""
    console.print(Panel.fit(
        "[bold cyan]支持的限制性内切酶列表[/bold cyan]",
        border_style="cyan"
    ))

    if detail:
        table = Table(box=box.ROUNDED)
        table.add_column("酶名称", style="cyan")
        table.add_column("识别序列")
        table.add_column("切割位点")
        table.add_column("甲基化敏感", justify="center")

        for name, info in COMMON_ENZYMES.items():
            meth = "[yellow]是[/yellow]" if info.methyl_sensitive else "否"
            table.add_row(
                name,
                info.recognition_seq,
                info.cut_site or "-",
                meth
            )
        console.print(table)
    else:
        enzymes = list(COMMON_ENZYMES.keys())
        for i in range(0, len(enzymes), 4):
            row = "  ".join(f"[cyan]{e:12s}[/cyan]" for e in enzymes[i:i+4])
            console.print(row)

    console.print(f"\n共 {len(COMMON_ENZYMES)} 种酶")


@cli.command()
@click.argument('input_file', type=click.Path(exists=True))
@click.option('--output', '-o', type=click.Path(), help='输出文件路径')
@click.option('--format', 'output_format', type=click.Choice(['text', 'json', 'html']), default='text', help='报告格式')
def validate(input_file, output, output_format):
    """综合验证：序列分析 + 酶切位点检查

    INPUT_FILE: FASTA 格式的序列文件
    """
    console.print(Panel.fit(
        "[bold cyan]SynBio CLI - 综合验证[/bold cyan]\n"
        f"输入文件: {input_file}",
        border_style="cyan"
    ))

    checker = EnzymeChecker()
    analyzer = SequenceAnalyzer()

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        progress.add_task("正在验证序列...", total=None)

        try:
            from Bio import SeqIO
            sequences = {}
            for record in SeqIO.parse(input_file, "fasta"):
                sequences[record.id] = str(record.seq)
        except Exception as e:
            console.print(f"[bold red]错误: {e}[/bold red]")
            sys.exit(1)

        enzyme_results = checker.batch_check(sequences)
        analysis_results = analyzer.analyze_batch(sequences)

    console.print("\n[bold]酶切位点检查结果:[/bold]")
    display_results(enzyme_results)

    console.print("\n[bold]序列分析结果:[/bold]")
    table = Table(box=box.ROUNDED)
    table.add_column("序列ID", style="cyan", no_wrap=True)
    table.add_column("长度", justify="right")
    table.add_column("GC含量", justify="right")
    table.add_column("状态", justify="center")

    for result in analysis_results:
        status = "[green]✓[/green]" if result.is_valid else "[red]✗[/red]"
        table.add_row(
            result.sequence_id,
            str(result.length),
            f"{result.gc_content:.1f}%",
            status
        )
    console.print(table)

    has_issues = any(r.has_conflict for r in enzyme_results) or any(not r.is_valid for r in analysis_results)

    if output:
        report = {
            "enzyme_results": [r.to_dict() for r in enzyme_results],
            "analysis_results": [r.to_dict() for r in analysis_results],
            "has_issues": has_issues
        }
        with open(output, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        console.print(f"\n[green]报告已保存到: {output}[/green]")

    if has_issues:
        console.print(f"\n[yellow]⚠ 发现问题，请检查上方报告[/yellow]")
        sys.exit(1)
    else:
        console.print(f"\n[green]✓ 所有序列验证通过[/green]")


def display_results(results):
    """显示批量检查结果"""
    table = Table(box=box.ROUNDED)
    table.add_column("序列ID", style="cyan", no_wrap=True)
    table.add_column("长度", justify="right")
    table.add_column("位点数", justify="right")
    table.add_column("状态", justify="center")

    for result in results:
        if result.has_conflict:
            status = "[red]✗ 冲突[/red]"
        elif result.total_sites > 0:
            status = f"[yellow]⚠ {result.total_sites}个位点[/yellow]"
        else:
            status = "[green]✓ 无位点[/green]"

        table.add_row(
            result.sequence_id,
            str(result.sequence_length),
            str(result.total_sites),
            status
        )

    console.print(table)

    if any(r.has_conflict for r in results):
        console.print("\n[bold red]冲突详情:[/bold red]")
        for result in results:
            if result.has_conflict:
                console.print(f"\n  [red]{result.sequence_id}:[/red]")
                for detail in result.conflict_details:
                    console.print(f"    - {detail}")


def display_single_result(result):
    """显示单个序列检查结果"""
    console.print(f"\n[bold]序列:[/bold] {result.sequence_id}")
    console.print(f"[bold]长度:[/bold] {result.sequence_length} bp")
    console.print(f"[bold]位点数:[/bold] {result.total_sites}")

    if result.sites:
        table = Table(title="酶切位点详情", box=box.ROUNDED)
        table.add_column("酶", style="cyan")
        table.add_column("位置", justify="right")
        table.add_column("链")
        table.add_column("序列")
        table.add_column("上下文")

        for site in result.sites:
            table.add_row(
                site.enzyme,
                str(site.position),
                site.strand,
                site.sequence,
                f"...{site.context}..."
            )
        console.print(table)

    if result.has_conflict:
        console.print(f"\n[bold red]存在冲突:[/bold red]")
        for detail in result.conflict_details:
            console.print(f"  - {detail}")


if __name__ == '__main__':
    cli()
