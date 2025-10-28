"""Example usage of the Deep Research pipeline."""

import json
from pathlib import Path
import time

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt

from deep_research.evaluation import Evaluator
from deep_research.pipeline import ResearchPipeline


def display_welcome():
    """Display welcome message and instructions."""
    console = Console()
    console.print("\n")
    console.print(Panel.fit(
        "[bold blue]Deep Research PoC[/bold blue]\n\n"
        "An AI-powered research pipeline using multiple models for:\n"
        "• Comprehensive information gathering\n"
        "• Fact verification\n"
        "• Risk assessment\n"
        "• Detailed reporting",
        title="Welcome",
        border_style="blue"
    ))
    console.print("\n")


def get_research_query():
    """Get research query from user."""
    console = Console()
    console.print(Panel(
        "Enter your research query in the following format:\n"
        "[yellow]Research target: 'Name/Topic' | type: person/org/topic/event | depth: 1-3[/yellow]\n\n"
        "Example: [green]Research target: 'Dr. Elena Vasquez' | type: person | depth: 2[/green]",
        title="Query Format",
        border_style="yellow"
    ))
    
    return Prompt.ask("\n[bold blue]Enter your query[/bold blue]")


def save_results(results: dict, output_dir: Path):
    """Save research results to files."""
    output_dir.mkdir(exist_ok=True)
    
    # Save report
    with open(output_dir / "report.md", "w") as f:
        f.write(results["report"])
    
    # Save facts
    with open(output_dir / "facts.json", "w") as f:
        json.dump([fact.model_dump() for fact in results["facts"]], f, indent=2)
    
    # Save execution log
    with open(output_dir / "execution_log.json", "w") as f:
        json.dump({
            "audit_summary": results["audit_summary"],
            "events": [event.model_dump() for event in results["events"]]
        }, f, indent=2)


def main():
    """Run example research and evaluation."""
    console = Console()
    
    # Display welcome
    display_welcome()
    
    # Get query from user
    query = get_research_query()
    
    # Initialize and run pipeline
    pipeline = ResearchPipeline()
    
    console.print("\n[bold green]Starting research pipeline...[/bold green]\n")
    time.sleep(1)  # Brief pause for effect
    
    results = pipeline.run(query)
    
    # Save results
    output_dir = Path("output")
    save_results(results, output_dir)
    
    console.print("\n[bold blue]Results saved to:[/bold blue]")
    console.print(f"• Report: [yellow]output/report.md[/yellow]")
    console.print(f"• Facts: [yellow]output/facts.json[/yellow]")
    console.print(f"• Logs: [yellow]output/execution_log.json[/yellow]")
    
    # Offer to run evaluation
    if Prompt.ask("\n[bold blue]Run evaluation suite?[/bold blue]", choices=["y", "n"], default="n") == "y":
        console.print("\n[bold green]Running evaluation suite...[/bold green]\n")
        evaluator = Evaluator(output_dir / "evaluation")
        eval_results = evaluator.run_evaluation(pipeline)
        
        console.print("\n[bold blue]Evaluation Results:[/bold blue]")
        console.print(Panel(
            json.dumps(eval_results["summary"], indent=2),
            title="Evaluation Summary",
            border_style="blue"
        ))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        Console().print("\n[bold red]Research interrupted by user[/bold red]")
    except Exception as e:
        console = Console()
        console.print("\n[bold red]Error occurred during execution:[/bold red]")
        console.print(Panel(
            f"[red]{str(e)}[/red]\n\n"
            f"[yellow]Type: {type(e).__name__}[/yellow]\n"
            "[white]Traceback:[/white]",
            title="Error Details",
            border_style="red"
        ))
        
        # Print full traceback
        import traceback
        console.print("[dim]" + "".join(traceback.format_exc()) + "[/dim]")
        
        # Print additional context if available
        if hasattr(e, "__context__") and e.__context__:
            console.print("\n[yellow]Caused by:[/yellow]")
            console.print(f"[dim]{str(e.__context__)}[/dim]")