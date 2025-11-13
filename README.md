# 🚜 FAI-Farm: Hierarchical Multi-Agent Farming Simulation

A laptop-runnable hierarchical multi-agent farming simulation demonstrating:
- **Knowledge Representation & Reasoning** (Experta)
- **Constraint Satisfaction** (OR-Tools CSP)
- **Action Planning** (PDDL with unified-planning)
- **Multi-Agent Coordination** (LangGraph-inspired orchestration)
- **Agent-Based Simulation** (Mesa framework)

## 🎯 Project Goals

1. **Demonstrate explicit knowledge representation & logical inference** through forward-chaining rules
2. **Perform multi-agent planning and coordination** using PDDL and CSP scheduling
3. **Simulate agent movement and world effects** on a Mesa grid with visualization
4. **Provide reproducible demo** that runs on a laptop with tests, logs, and KPI charts

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      MASTER AGENT                            │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐      │
│  │  Knowledge   │  │  Reasoning   │  │   Planning   │      │
│  │     Base     │  │   (Experta)  │  │    (PDDL)    │      │
│  └──────────────┘  └──────────────┘  └──────────────┘      │
│  ┌──────────────────────────────────────────────────┐      │
│  │         CSP Scheduler (OR-Tools)                  │      │
│  └──────────────────────────────────────────────────┘      │
└─────────────────────────┬───────────────────────────────────┘
                          │
                ┌─────────┴──────────┐
                │  Message Bus +     │
                │   Blackboard       │
                └─────────┬──────────┘
                          │
     ┌────────────────────┼────────────────────┐
     │                    │                    │
┌────▼────┐         ┌────▼────┐         ┌────▼────┐
│ Plough  │         │ Sowing  │         │  Water  │
│ Agent   │         │ Agent   │         │  Agent  │
└─────────┘         └─────────┘         └─────────┘
┌─────────┐         ┌─────────┐         ┌─────────┐
│Obstacle │         │ Harvest │         │  Drone  │
│ Agent   │         │ Agent   │         │  Agent  │
└─────────┘         └─────────┘         └─────────┘
     │                    │                    │
     └────────────────────┼────────────────────┘
                          │
                    ┌─────▼─────┐
                    │ Mesa Grid │
                    │Environment│
                    └───────────┘
```

## 📁 Project Structure

```
FAI_Farm/
├── agents/              # Agent implementations
│   ├── agent_base.py       # Base agent class
│   ├── master_agent.py     # Master coordinator
│   ├── plough_agent.py     # Ploughing agent
│   ├── sowing_agent.py     # Sowing agent
│   ├── water_agent.py      # Watering agent
│   ├── harvest_agent.py    # Harvesting agent
│   ├── obstacle_agent.py   # Disease treatment
│   └── drone_agent.py      # Scouting drone
├── app/                 # Application bootstrap
│   ├── sim_boot.py         # Simulation initialization
│   └── api.py              # FastAPI server (optional)
├── csp/                 # Constraint satisfaction
│   ├── scheduler.py        # OR-Tools scheduler
│   └── constraints.py      # Constraint definitions
├── dashboard/           # Visualization
│   ├── app_streamlit.py    # Streamlit dashboard
│   └── charts.py           # Chart utilities
├── data/                # Data and logs
├── orchestration/       # Coordination layer
│   ├── messages.py         # Message bus
│   ├── blackboard.py       # Shared state
│   └── langgraph_setup.py  # Orchestration graph
├── planning/            # PDDL planning
│   ├── domain.pddl         # PDDL domain
│   ├── problem_small.pddl  # Example problem
│   └── planner.py          # Planner wrapper
├── reasoning/           # Knowledge & reasoning
│   ├── kb_facts.json       # Knowledge base
│   ├── rules.py            # Experta rules
│   └── experta_engine.py   # Reasoning engine
├── simulation/          # Mesa simulation
│   ├── farm_env.py         # Farm environment
│   ├── plot_cell.py        # Cell representation
│   └── model.py            # Mesa model
├── tests/               # Unit & integration tests
├── requirements.txt     # Dependencies
├── run.py              # Main launcher
├── Makefile            # Common operations
└── README.md           # This file
```

## 🚀 Quick Start

### 1. Installation

```bash
# Clone the repository
git clone <repository-url>
cd FAI_Farm

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Run Simulation

```bash
# Run small scenario (10x10 grid)
python run.py --scenario small

# Run medium scenario with custom steps
python run.py --scenario medium --steps 100

# Run with ablations (disable CSP or PDDL)
python run.py --scenario large --no-csp --no-pddl

# Run headless mode
python run.py --headless --steps 50
```

### 3. View Dashboard

```bash
# Open Streamlit dashboard
streamlit run dashboard/app_streamlit.py
```

## 📊 Scenarios

| Scenario | Grid Size | Agents | Resources       | Steps |
|----------|-----------|--------|-----------------|-------|
| Small    | 10x10     | 5      | 1 tractor, 1 pump | 50  |
| Medium   | 25x25     | 8      | 2 tractors, 2 pumps | 100 |
| Large    | 50x50     | 11     | 3 tractors, 3 pumps | 150 |

## 🧪 Testing

```bash
# Run all tests
pytest tests/

# Run specific test file
pytest tests/test_scheduler.py -v

# Run with coverage
pytest tests/ --cov=. --cov-report=html
```

## 🔑 Key Features

### 1. Knowledge Representation & Reasoning

- **Experta-based forward-chaining rules** for decision-making
- **Knowledge base** with crop info, agent capabilities, constraints
- **Reasoning traces** logged for human inspection

Example rule:
```python
@Rule(
    CellDiseased(position=MATCH.pos),
    AgentAvailable(agent_type="obstacle")
)
def handle_disease_urgent(self, pos, agent_id):
    # Assign treatment task with high priority
    self.declare(Action(action_type="treat_disease", target=pos, priority=10))
```

### 2. CSP Scheduling (OR-Tools)

- **Constraint satisfaction** for resource allocation
- **No-overlap constraints** for agent availability
- **Resource limits** (tractors, water pumps)
- **Travel time** and sequence constraints

### 3. PDDL Planning

- **Domain definition** with actions and preconditions
- **Problem generation** from current state
- **Action sequences** respecting dependencies
- **Fallback heuristic planner** when PDDL unavailable

### 4. Multi-Agent Coordination

- **Message bus** for agent communication
- **Blackboard pattern** for shared state
- **Orchestration graph** coordinating master-worker flow
- **Task dispatch** with priorities

### 5. Cell State Machine

Cells progress through states:
```
UNPREPARED → PLOUGHED → SOWN → GROWING → READY_TO_HARVEST → HARVESTED
                                  ↓
                            NEED_WATER / DISEASED
```

## 📈 Evaluation Metrics

The system tracks:
- **Makespan**: Total time to complete all tasks
- **Water efficiency**: Harvest yield per unit water
- **Distance traveled**: Total agent movement
- **Tasks completed**: Number of successful actions
- **Disease incidents**: Count of disease occurrences
- **Completion rate**: Percentage of cells harvested

## 🎓 Academic Context

This project demonstrates:

| Criterion | Weight | Implementation |
|-----------|--------|----------------|
| Functionality | 35% | Full multi-agent simulation with all components |
| Reasoning & KR | 30% | Experta rules + KB + reasoning traces |
| Planning & Multi-agent | 20% | PDDL + CSP + orchestration |
| Usability & Viz | 10% | Streamlit dashboard + logs |
| Documentation & Tests | 5% | README + tests + viva notes |

## 🔧 Configuration

Edit `reasoning/kb_facts.json` to configure:
- Crop types and properties
- Agent capabilities
- Resource limits per scenario
- Decision thresholds

## 📝 Reasoning Trace Example

```
=== REASONING TRACE ===

1. [14:32:15] Rule: handle_critical_water
   Decision: Critical water level (0.15) at (5, 7), assigning watering to watering_0
   Facts: {'position': (5, 7), 'water_level': 0.15, 'agent': 'watering_0', 'priority': 'HIGH'}

2. [14:32:15] Rule: handle_disease_urgent
   Decision: Disease detected at (12, 8), assigning treatment to obstacle_0
   Facts: {'position': (12, 8), 'agent': 'obstacle_0', 'priority': 'URGENT'}
```

## 🐛 Troubleshooting

**Issue**: Import errors
```bash
# Ensure you're in the project root and venv is activated
cd FAI_Farm
source .venv/bin/activate
pip install -r requirements.txt
```

**Issue**: No data in dashboard
```bash
# Run simulation first to generate data
python run.py --scenario small
# Then open dashboard
streamlit run dashboard/app_streamlit.py
```

**Issue**: OR-Tools or unified-planning not available
```bash
# Install explicitly
pip install ortools unified-planning
```

## 📚 Dependencies

Core libraries:
- **Mesa**: Agent-based modeling framework
- **Experta**: Expert system for reasoning
- **OR-Tools**: Constraint satisfaction
- **unified-planning**: PDDL planning interface
- **Streamlit**: Dashboard visualization
- **NetworkX**: Path planning
- **Plotly**: Interactive charts

## 🎯 Future Extensions

- ML-based disease detection (YOLOv8/MobileNet)
- ROS2 integration for real robot control
- Multi-farm coordination
- Weather simulation
- Market dynamics

## 👥 Contributors

This project was developed for the FAI course demonstrating hierarchical multi-agent systems with knowledge representation, reasoning, and planning.

## 📄 License

Academic project - See institution guidelines.

## 🙏 Acknowledgments

- Mesa framework for agent-based modeling
- Experta for rule-based reasoning
- OR-Tools for constraint satisfaction
- unified-planning for PDDL support

---

**For questions or issues**, please refer to the viva notes or contact the development team.

🚜 Happy Farming! 🌾
