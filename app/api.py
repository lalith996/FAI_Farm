"""FastAPI server for simulation control (optional)."""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Dict, Any, Optional
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent))

from app.sim_boot import SimulationBootstrap

app = FastAPI(title="FAI-Farm API", version="1.0.0")

# Global simulation instance
simulation: Optional[SimulationBootstrap] = None


class ScenarioRequest(BaseModel):
    """Request model for scenario configuration."""
    scenario: str = "small"
    enable_csp: bool = True
    enable_pddl: bool = True
    random_seed: Optional[int] = None


class StepRequest(BaseModel):
    """Request model for stepping simulation."""
    num_steps: int = 1


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "message": "FAI-Farm Multi-Agent Simulation API",
        "version": "1.0.0"
    }


@app.post("/api/reset")
async def reset_simulation(request: ScenarioRequest):
    """Reset and initialize simulation with scenario."""
    global simulation

    try:
        simulation = SimulationBootstrap(
            scenario=request.scenario,
            enable_csp=request.enable_csp,
            enable_pddl=request.enable_pddl,
            random_seed=request.random_seed
        )
        simulation.initialize()

        return {
            "status": "success",
            "message": f"Simulation initialized with scenario: {request.scenario}"
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/step")
async def step_simulation(request: StepRequest):
    """Step the simulation."""
    global simulation

    if not simulation:
        raise HTTPException(status_code=400, detail="Simulation not initialized")

    try:
        # Run steps
        metrics = simulation.run(num_steps=request.num_steps)

        # Get current state
        state = simulation.get_final_state()

        return {
            "status": "success",
            "current_step": state.get("step", 0),
            "metrics": metrics.get("summary", {})
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/state")
async def get_state():
    """Get current simulation state."""
    global simulation

    if not simulation:
        raise HTTPException(status_code=400, detail="Simulation not initialized")

    try:
        state = simulation.get_final_state()
        return {"status": "success", "state": state}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/metrics")
async def get_metrics():
    """Get simulation metrics."""
    global simulation

    if not simulation or not simulation.model:
        raise HTTPException(status_code=400, detail="Simulation not initialized")

    try:
        metrics = simulation.model.get_metrics()
        return {
            "status": "success",
            "metrics": metrics.get("summary", {})
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/assign")
async def assign_task(task_data: Dict[str, Any]):
    """Manually assign a task to an agent (for testing)."""
    global simulation

    if not simulation:
        raise HTTPException(status_code=400, detail="Simulation not initialized")

    try:
        # This would dispatch a task via the message bus
        simulation.message_bus.send_task_request(
            sender="api",
            recipient=task_data.get("agent_id", "unknown"),
            task_id=task_data.get("task_id", "manual_task"),
            task_type=task_data.get("task_type", "unknown"),
            target_location=tuple(task_data.get("location", (0, 0))),
            priority=task_data.get("priority", 5)
        )

        return {"status": "success", "message": "Task assigned"}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
