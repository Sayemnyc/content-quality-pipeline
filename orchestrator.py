"""Orchestrator. Runs Generator → Evaluator → Refiner in a loop until pass."""

from __future__ import annotations

import asyncio
import os
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import click
import yaml
from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.rule import Rule
from rich.table import Table
from rich.text import Text

from agents import evaluate_draft, generate_draft, refine_draft
from agents.evaluator import EvaluationResult


VOICES_DIR = Path(__file__).parent / "voices"
OUTPUT_DIR = Path(__file__).parent / "output"

console = Console()


@dataclass
class Iteration:
    number: int
    draft: str
    evaluation: EvaluationResult
    cost_usd: float = 0.0
    notes: list[str] = field(default_factory=list)


@dataclass
class PipelineRun:
    topic: str
    format: str
    platform: str
    voice_name: str
    threshold: int
    max_iterations: int
    iterations: list[Iteration] = field(default_factory=list)
    total_cost_usd: float = 0.0
    started_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def best(self) -> Iteration:
        return max(self.iterations, key=lambda it: it.evaluation.overall_score)

    def passed(self) -> bool:
        if not self.iterations:
            return False
        return self.best().evaluation.passed(self.threshold)


def load_voice(voice_name: str) -> dict:
    path = VOICES_DIR / f"{voice_name}.yaml"
    if not path.exists():
        available = sorted(p.stem for p in VOICES_DIR.glob("*.yaml"))
        raise click.ClickException(
            f"Voice '{voice_name}' not found. Available: {', '.join(available) or '(none)'}"
        )
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


async def run_pipeline(
    topic: str,
    format: str,
    platform: str,
    voice_config: dict,
    threshold: int,
    max_iterations: int,
    verbose: bool = False,
) -> PipelineRun:
    run = PipelineRun(
        topic=topic,
        format=format,
        platform=platform,
        voice_name=voice_config.get("name", "unnamed"),
        threshold=threshold,
        max_iterations=max_iterations,
    )

    _print_run_header(run)

    console.print(Rule("Iteration 1 · Generator", style="green"))
    gen_result = await generate_draft(topic, format, platform, voice_config)
    draft = gen_result.text
    _log_agent_call("generator", gen_result, verbose=verbose)
    if verbose:
        console.print(Panel(draft, title="draft v1", border_style="green"))

    eval_result = await evaluate_draft(draft, voice_config)
    _log_agent_call("evaluator", eval_result.agent_result, verbose=verbose)
    _print_evaluation(eval_result, threshold)

    iteration_one_cost = gen_result.cost_usd + eval_result.agent_result.cost_usd
    run.total_cost_usd += iteration_one_cost
    run.iterations.append(
        Iteration(number=1, draft=draft, evaluation=eval_result, cost_usd=iteration_one_cost)
    )

    if eval_result.passed(threshold):
        return run

    for n in range(2, max_iterations + 1):
        console.print(Rule(f"Iteration {n} · Refiner", style="blue"))
        prev = run.iterations[-1]
        ref_result = await refine_draft(prev.draft, prev.evaluation.failures, voice_config)
        draft = ref_result.text
        _log_agent_call("refiner", ref_result, verbose=verbose)
        if verbose:
            console.print(Panel(draft, title=f"draft v{n}", border_style="blue"))

        eval_result = await evaluate_draft(draft, voice_config)
        _log_agent_call("evaluator", eval_result.agent_result, verbose=verbose)
        _print_evaluation(eval_result, threshold)

        iter_cost = ref_result.cost_usd + eval_result.agent_result.cost_usd
        run.total_cost_usd += iter_cost
        run.iterations.append(
            Iteration(number=n, draft=draft, evaluation=eval_result, cost_usd=iter_cost)
        )

        if eval_result.passed(threshold):
            return run

    return run


def save_final_draft(run: PipelineRun, output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    best = run.best()
    slug = _slugify(run.topic)[:60]
    timestamp = run.started_at.strftime("%Y%m%d-%H%M%S")
    path = output_dir / f"{timestamp}-{run.voice_name.lower()}-{slug}.md"

    frontmatter = [
        "---",
        f"date: {run.started_at.isoformat()}",
        f"voice: {run.voice_name}",
        f"topic: {_yaml_escape(run.topic)}",
        f"format: {run.format}",
        f"platform: {run.platform}",
        f"iterations: {len(run.iterations)}",
        f"final_score: {best.evaluation.overall_score}",
        f"threshold: {run.threshold}",
        f"passed: {str(run.passed()).lower()}",
        f"total_cost_usd: {run.total_cost_usd:.4f}",
        "---",
        "",
    ]
    path.write_text("\n".join(frontmatter) + best.draft + "\n", encoding="utf-8")
    return path


def save_history(run: PipelineRun, output_dir: Path) -> Path:
    history_dir = output_dir / f"{run.started_at.strftime('%Y%m%d-%H%M%S')}-{run.voice_name.lower()}-history"
    history_dir.mkdir(parents=True, exist_ok=True)
    for it in run.iterations:
        body = [
            f"# Iteration {it.number}",
            f"score: {it.evaluation.overall_score}/10",
            f"summary: {it.evaluation.summary}",
            "",
            "## Draft",
            "",
            it.draft,
            "",
            "## Failures",
            "",
        ]
        if not it.evaluation.failures:
            body.append("(none)")
        else:
            for f in it.evaluation.failures:
                body.append(f"- **{f.get('rule_id')}**: {f.get('location')}")
                body.append(f"  - suggestion: {f.get('suggestion')}")
        (history_dir / f"iter-{it.number:02d}.md").write_text("\n".join(body) + "\n", encoding="utf-8")
    return history_dir


def _print_run_header(run: PipelineRun) -> None:
    table = Table(show_header=False, box=None, padding=(0, 1))
    table.add_row("topic", run.topic)
    table.add_row("format", run.format)
    table.add_row("platform", run.platform)
    table.add_row("voice", run.voice_name)
    table.add_row("threshold", f"{run.threshold}/10")
    table.add_row("max iterations", str(run.max_iterations))
    console.print(Panel(table, title="content quality pipeline", border_style="cyan"))


def _log_agent_call(agent_name: str, result, verbose: bool = False) -> None:
    color = {"generator": "green", "evaluator": "yellow", "refiner": "blue"}.get(agent_name, "white")
    timestamp = datetime.now(timezone.utc).strftime("%H:%M:%S")
    line = (
        f"[{color}][{timestamp}][/{color}] "
        f"{agent_name:<10} "
        f"in:{result.input_tokens:>6}  out:{result.output_tokens:>6}  "
        f"cost:{result.cost_str()}  "
        f"{result.duration_seconds:.2f}s"
    )
    console.print(line)


def _print_evaluation(eval_result: EvaluationResult, threshold: int) -> None:
    score = eval_result.overall_score
    if score >= threshold:
        score_text = Text(f"{score}/10  PASS", style="bold green")
    elif score >= max(threshold - 2, 0):
        score_text = Text(f"{score}/10  close", style="bold yellow")
    else:
        score_text = Text(f"{score}/10  fail", style="bold red")
    console.print(score_text)
    if eval_result.summary:
        console.print(f"  [dim]{eval_result.summary}[/dim]")
    if eval_result.failures:
        for f in eval_result.failures:
            console.print(
                f"  [red]✗[/red] {f.get('rule_id', '?')}: "
                f"[dim]{f.get('location', '')}[/dim]"
            )


def _slugify(text: str) -> str:
    slug = re.sub(r"[^\w\s-]", "", text.lower()).strip()
    slug = re.sub(r"[\s_-]+", "-", slug)
    return slug or "untitled"


def _yaml_escape(text: str) -> str:
    if any(c in text for c in [":", "#", "'", '"', "\n"]):
        escaped = text.replace('"', '\\"')
        return f'"{escaped}"'
    return text


@click.command()
@click.option("--topic", required=True, help="What the content is about.")
@click.option("--format", "format_", required=True, help="e.g. linkedin-post, tiktok-hook, substack-intro.")
@click.option("--platform", default=None, help="Defaults to the format's primary platform.")
@click.option("--voice", default="sayemflow", help="Voice config name (file in voices/, without .yaml).")
@click.option("--threshold", type=int, default=None, help="Override the voice's pass threshold.")
@click.option("--max-iterations", type=int, default=5, help="Stop after N iterations to cap cost.")
@click.option("--verbose", is_flag=True, default=False, help="Print every draft and full agent metadata.")
@click.option("--save-history", is_flag=True, default=False, help="Save every iteration to output/<run>-history/.")
def cli(
    topic: str,
    format_: str,
    platform: Optional[str],
    voice: str,
    threshold: Optional[int],
    max_iterations: int,
    verbose: bool,
    save_history: bool,
) -> None:
    """Run the multi-agent content quality pipeline."""
    load_dotenv()
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise click.ClickException(
            "ANTHROPIC_API_KEY is not set. Copy .env.example to .env and add your key."
        )

    voice_config = load_voice(voice)
    effective_threshold = threshold if threshold is not None else int(voice_config.get("threshold", 8))
    effective_platform = platform or _infer_platform(format_)

    run = asyncio.run(
        run_pipeline(
            topic=topic,
            format=format_,
            platform=effective_platform,
            voice_config=voice_config,
            threshold=effective_threshold,
            max_iterations=max_iterations,
            verbose=verbose,
        )
    )

    console.print(Rule("Result", style="cyan"))
    best = run.best()
    status = "PASS" if run.passed() else "MAX ITERATIONS REACHED"
    color = "green" if run.passed() else "yellow"
    console.print(
        f"[bold {color}]{status}[/bold {color}]  "
        f"final score {best.evaluation.overall_score}/{effective_threshold}  "
        f"after {len(run.iterations)} iteration(s)  "
        f"total cost: ${run.total_cost_usd:.4f}"
    )

    final_path = save_final_draft(run, OUTPUT_DIR)
    console.print(f"[dim]final draft saved to[/dim] [bold]{final_path}[/bold]")

    if save_history:
        history_path = save_history_files(run)
        console.print(f"[dim]iteration history saved to[/dim] [bold]{history_path}[/bold]")


def save_history_files(run: PipelineRun) -> Path:
    return save_history(run, OUTPUT_DIR)


def _infer_platform(format_: str) -> str:
    fmt = format_.lower()
    if "tiktok" in fmt:
        return "tiktok"
    if "linkedin" in fmt:
        return "linkedin"
    if "substack" in fmt or "newsletter" in fmt:
        return "substack"
    if "ig" in fmt or "instagram" in fmt:
        return "instagram"
    if "tweet" in fmt or "x-post" in fmt:
        return "x"
    return "general"


if __name__ == "__main__":
    try:
        cli()
    except KeyboardInterrupt:
        console.print("\n[yellow]interrupted[/yellow]")
        sys.exit(130)
