#!/usr/bin/env python3
"""Main launcher for FAI-Farm simulation."""

import argparse
import sys
from pathlib import Path
import logging

# Add current directory to path
sys.path.append(str(Path(__file__).parent))

from app.sim_boot import SimulationBootstrap, setup_logging


def parse_arguments():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="FAI-Farm: Hierarchical Multi-Agent Farming Simulation",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python run.py --scenario small
  python run.py --scenario medium --steps 100
  python run.py --scenario large --no-csp --no-pddl
  python run.py --headless --steps 50

After running, view results with:
  streamlit run dashboard/app_streamlit.py
        """
    )

    parser.add_argument(
        "--scenario",
        type=str,
        choices=["small", "medium", "large"],
        default="small",
        help="Scenario to run (default: small)"
    )

    parser.add_argument(
        "--steps",
        type=int,
        default=None,
        help="Number of simulation steps (default: scenario-dependent)"
    )

    parser.add_argument(
        "--no-csp",
        action="store_true",
        help="Disable CSP scheduling"
    )

    parser.add_argument(
        "--no-pddl",
        action="store_true",
        help="Disable PDDL planning"
    )

    parser.add_argument(
        "--headless",
        action="store_true",
        help="Run without visualization"
    )

    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Random seed for reproducibility"
    )

    parser.add_argument(
        "--log-level",
        type=str,
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default="INFO",
        help="Logging level (default: INFO)"
    )

    parser.add_argument(
        "--output",
        type=str,
        default="data/simulation_results.csv",
        help="Output file for results (default: data/simulation_results.csv)"
    )

    return parser.parse_args()


def print_banner():
    """Print application banner."""
    banner = """
    ╔═══════════════════════════════════════════════════════════════╗
    ║                                                               ║
    ║                    🚜  FAI-FARM  🌾                           ║
    ║                                                               ║
    ║        Hierarchical Multi-Agent Farming Simulation            ║
    ║                                                               ║
    ║    Features:                                                  ║
    ║    ✓ Knowledge Representation & Reasoning (Experta)          ║
    ║    ✓ CSP Scheduling (OR-Tools)                               ║
    ║    ✓ PDDL Planning (unified-planning)                        ║
    ║    ✓ Multi-Agent Coordination (LangGraph-inspired)           ║
    ║    ✓ Mesa Simulation Framework                               ║
    ║                                                               ║
    ╚═══════════════════════════════════════════════════════════════╝
    """
    print(banner)


def main():
    """Main entry point."""
    args = parse_arguments()

    # Setup logging
    setup_logging(args.log_level)
    logger = logging.getLogger("Main")

    # Print banner
    print_banner()

    # Print configuration
    print("\n📋 Configuration:")
    print(f"   Scenario: {args.scenario}")
    print(f"   CSP Scheduling: {'✗ DISABLED' if args.no_csp else '✓ ENABLED'}")
    print(f"   PDDL Planning: {'✗ DISABLED' if args.no_pddl else '✓ ENABLED'}")
    print(f"   Headless Mode: {'✓ YES' if args.headless else '✗ NO'}")
    if args.seed:
        print(f"   Random Seed: {args.seed}")
    print()

    try:
        # Initialize simulation
        print("🔧 Initializing simulation...")
        simulation = SimulationBootstrap(
            scenario=args.scenario,
            enable_csp=not args.no_csp,
            enable_pddl=not args.no_pddl,
            random_seed=args.seed
        )

        simulation.initialize()
        print("✓ Initialization complete\n")

        # Run simulation
        print(f"🚀 Running simulation...")
        metrics = simulation.run(num_steps=args.steps)

        print("\n✓ Simulation complete!\n")

        # Print summary
        summary = metrics.get("summary", {})
        print("📊 Results Summary:")
        print(f"   Total Steps: {summary.get('total_steps', 'N/A')}")
        print(f"   Total Harvested: {summary.get('final_harvest', 0):.2f} units")
        print(f"   Water Used: {summary.get('total_water', 0):.2f} units")
        print(f"   Disease Incidents: {summary.get('disease_count', 0)}")
        print(f"   Completion Rate: {summary.get('completion_rate', 0)*100:.1f}%")
        print()

        # Save results
        print(f"💾 Saving results to {args.output}...")
        simulation.save_results(args.output)
        print("✓ Results saved\n")

        # Instructions for viewing
        if not args.headless:
            print("📈 To view the dashboard, run:")
            print("   streamlit run dashboard/app_streamlit.py")
            print()

        print("🎉 All done! Thank you for using FAI-Farm.")

        return 0

    except KeyboardInterrupt:
        print("\n⚠️  Simulation interrupted by user")
        return 1

    except Exception as e:
        logger.error(f"Simulation failed: {e}", exc_info=True)
        print(f"\n❌ Error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
