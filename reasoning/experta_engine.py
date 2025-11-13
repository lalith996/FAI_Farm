"""Experta-based reasoning engine for farm management."""

from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime
import json
import logging
from pathlib import Path

from .rules import (
    FarmRules,
    CellNeedsWater,
    CellDiseased,
    CellReadyHarvest,
    CellUnprepared,
    CellPloughed,
    AgentAvailable,
    ResourceAvailable,
    TaskPriority,
    WeatherCondition
)


@dataclass
class ReasoningTrace:
    """Represents a reasoning trace entry."""
    timestamp: datetime
    rule_name: str
    message: str
    facts: Dict[str, Any]
    actions_generated: List[Dict[str, Any]] = field(default_factory=list)


class FarmKnowledgeEngine:
    """Wrapper for Experta-based farm reasoning engine."""

    def __init__(self, kb_path: Optional[str] = None):
        """
        Initialize the knowledge engine.

        Args:
            kb_path: Path to knowledge base JSON file
        """
        self.engine = FarmRules()
        self.kb_path = kb_path or "reasoning/kb_facts.json"
        self.knowledge_base = self._load_knowledge_base()
        self.traces: List[ReasoningTrace] = []
        self.logger = logging.getLogger("FarmKnowledgeEngine")

    def _load_knowledge_base(self) -> Dict[str, Any]:
        """
        Load knowledge base from JSON file.

        Returns:
            Dictionary with KB facts
        """
        try:
            kb_file = Path(self.kb_path)
            if kb_file.exists():
                with open(kb_file, 'r') as f:
                    kb = json.load(f)
                self.logger.info(f"Loaded knowledge base from {self.kb_path}")
                return kb
            else:
                self.logger.warning(f"KB file not found: {self.kb_path}, using empty KB")
                return {}
        except Exception as e:
            self.logger.error(f"Error loading KB: {e}")
            return {}

    def update_knowledge_base(self, updates: Dict[str, Any]) -> None:
        """
        Update knowledge base with new facts.

        Args:
            updates: Dictionary with updates
        """
        self.knowledge_base.update(updates)
        self.logger.info("Knowledge base updated")

    def add_fact(self, fact_type: str, **kwargs) -> None:
        """
        Add a fact to the engine.

        Args:
            fact_type: Type of fact to add
            **kwargs: Fact parameters
        """
        fact_map = {
            "cell_needs_water": CellNeedsWater,
            "cell_diseased": CellDiseased,
            "cell_ready_harvest": CellReadyHarvest,
            "cell_unprepared": CellUnprepared,
            "cell_ploughed": CellPloughed,
            "agent_available": AgentAvailable,
            "resource_available": ResourceAvailable,
            "task_priority": TaskPriority,
            "weather": WeatherCondition
        }

        fact_class = fact_map.get(fact_type)
        if fact_class:
            self.engine.declare(fact_class(**kwargs))
            self.logger.debug(f"Declared fact: {fact_type} with {kwargs}")
        else:
            self.logger.warning(f"Unknown fact type: {fact_type}")

    def add_facts_from_environment(
        self,
        environment_state: Dict[str, Any],
        agent_states: List[Dict[str, Any]],
        resources: Dict[str, int]
    ) -> None:
        """
        Add facts from current environment state.

        Args:
            environment_state: Current environment state
            agent_states: List of agent status reports
            resources: Available resources
        """
        # Add cell facts
        cells_needing_action = environment_state.get("cells_needing_action", {})

        for pos in cells_needing_action.get("water", []):
            cell_info = environment_state.get("cell_info", {}).get(str(pos), {})
            water_level = cell_info.get("water_level", 0.0)
            self.add_fact("cell_needs_water", position=pos, water_level=water_level)

        for pos in cells_needing_action.get("treat", []):
            self.add_fact("cell_diseased", position=pos)

        for pos in cells_needing_action.get("harvest", []):
            self.add_fact("cell_ready_harvest", position=pos)

        for pos in cells_needing_action.get("plough", []):
            self.add_fact("cell_unprepared", position=pos)

        for pos in cells_needing_action.get("sow", []):
            self.add_fact("cell_ploughed", position=pos)

        # Add agent facts
        for agent in agent_states:
            if agent.get("status") == "idle":
                self.add_fact(
                    "agent_available",
                    agent_type=agent.get("agent_type"),
                    agent_id=agent.get("agent_id")
                )

        # Add resource facts
        for resource_type, count in resources.items():
            if count > 0:
                self.add_fact("resource_available", resource_type=resource_type)

        # Add task priorities
        self.add_fact("task_priority", task="scout", frequency=10)

        # Add weather (default to normal)
        weather = environment_state.get("weather", "normal")
        self.add_fact("weather", condition=weather)

    def run_inference(self) -> List[Dict[str, Any]]:
        """
        Run forward-chaining inference.

        Returns:
            List of recommended actions
        """
        self.logger.info("Starting inference...")

        # Clear previous actions
        self.engine.clear_actions()

        # Reset the engine
        self.engine.reset()

        # Run inference
        self.engine.run()

        # Get recommended actions
        actions = self.engine.get_recommended_actions()

        # Get reasoning trace
        trace_entries = self.engine.get_reasoning_trace()

        # Store traces
        for entry in trace_entries:
            trace = ReasoningTrace(
                timestamp=datetime.now(),
                rule_name=entry["rule"],
                message=entry["message"],
                facts=entry["facts"],
                actions_generated=[a for a in actions if a.get("priority") == entry["facts"].get("priority")]
            )
            self.traces.append(trace)

        self.logger.info(f"Inference complete. Generated {len(actions)} actions from {len(trace_entries)} rules")

        return actions

    def reason_and_recommend(
        self,
        environment_state: Dict[str, Any],
        agent_states: List[Dict[str, Any]],
        resources: Dict[str, int]
    ) -> tuple[List[Dict[str, Any]], List[ReasoningTrace]]:
        """
        Perform reasoning and generate recommendations.

        Args:
            environment_state: Current environment state
            agent_states: List of agent status reports
            resources: Available resources

        Returns:
            Tuple of (recommended actions, reasoning traces)
        """
        # Add facts from current state
        self.add_facts_from_environment(environment_state, agent_states, resources)

        # Run inference
        actions = self.run_inference()

        return actions, self.traces

    def get_reasoning_trace_text(self, limit: Optional[int] = None) -> str:
        """
        Get human-readable reasoning trace.

        Args:
            limit: Maximum number of recent traces to include

        Returns:
            Formatted trace text
        """
        traces = self.traces[-limit:] if limit else self.traces

        lines = ["=== REASONING TRACE ===\n"]

        for i, trace in enumerate(traces, 1):
            lines.append(f"{i}. [{trace.timestamp.strftime('%H:%M:%S')}] Rule: {trace.rule_name}")
            lines.append(f"   Decision: {trace.message}")
            lines.append(f"   Facts: {trace.facts}")
            if trace.actions_generated:
                lines.append(f"   Actions: {trace.actions_generated}")
            lines.append("")

        return "\n".join(lines)

    def save_trace_to_file(self, filepath: str) -> None:
        """
        Save reasoning trace to file.

        Args:
            filepath: Path to save trace
        """
        try:
            with open(filepath, 'w') as f:
                f.write(self.get_reasoning_trace_text())
            self.logger.info(f"Saved reasoning trace to {filepath}")
        except Exception as e:
            self.logger.error(f"Error saving trace: {e}")

    def get_crop_info(self, crop_type: str) -> Optional[Dict[str, Any]]:
        """
        Get crop information from KB.

        Args:
            crop_type: Type of crop

        Returns:
            Crop info dictionary or None
        """
        return self.knowledge_base.get("crop_types", {}).get(crop_type)

    def get_agent_capabilities(self, agent_type: str) -> Optional[Dict[str, Any]]:
        """
        Get agent capabilities from KB.

        Args:
            agent_type: Type of agent

        Returns:
            Agent capabilities or None
        """
        return self.knowledge_base.get("agent_capabilities", {}).get(agent_type)

    def get_thresholds(self) -> Dict[str, float]:
        """
        Get decision thresholds from KB.

        Returns:
            Dictionary of thresholds
        """
        return self.knowledge_base.get("thresholds", {})

    def query_knowledge(self, query_type: str, **params) -> Any:
        """
        Query the knowledge base.

        Args:
            query_type: Type of query
            **params: Query parameters

        Returns:
            Query result
        """
        if query_type == "crop_growth_time":
            crop_type = params.get("crop_type")
            crop_info = self.get_crop_info(crop_type)
            return crop_info.get("growth_time") if crop_info else None

        elif query_type == "water_requirement":
            crop_type = params.get("crop_type")
            crop_info = self.get_crop_info(crop_type)
            return crop_info.get("water_requirement") if crop_info else None

        elif query_type == "action_prerequisites":
            agent_type = params.get("agent_type")
            capabilities = self.get_agent_capabilities(agent_type)
            return capabilities.get("prerequisites") if capabilities else []

        elif query_type == "resource_limit":
            scenario = params.get("scenario", "medium_scenario")
            resource_type = params.get("resource_type")
            limits = self.knowledge_base.get("resource_limits", {}).get(scenario, {})
            return limits.get(resource_type)

        else:
            self.logger.warning(f"Unknown query type: {query_type}")
            return None

    def clear_traces(self) -> None:
        """Clear reasoning traces."""
        self.traces = []
        self.logger.info("Cleared reasoning traces")
