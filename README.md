# 📚 Bookstore Management System with Ontology and Multi-Agent Simulation

A sophisticated bookstore simulation system that combines **OWL ontologies**, **SWRL reasoning**, **multi-agent systems (Mesa)**, and **graph databases (Neo4j)** to create an intelligent, autonomous bookstore management platform with real-time visualization.

## 🎯 Overview

This project demonstrates the integration of semantic web technologies with agent-based modeling to simulate a fully autonomous bookstore where:
- **Customer agents** autonomously browse and purchase books
- **Employee agents** monitor inventory and restock items based on SWRL rule inferences
- **OWL ontology** defines the knowledge base and business logic
- **Neo4j graph database** tracks relationships and purchase patterns
- **Streamlit dashboard** provides real-time visualization and control

## ✨ Key Features

### Semantic Web & Knowledge Representation
- **OWL 2 Ontology** with classes for Books, Authors, Customers, Employees, Inventory, and Orders
- **SWRL Rules** for automated reasoning (e.g., automatic restock triggers)
- **Pellet Reasoner** integration for inference and consistency checking
- Rich metadata including book descriptions, ratings, genres, and formats

### Multi-Agent System
- **Customer Agents**: Autonomously purchase books based on availability
- **Employee Agents**: React to reasoner inferences to restock low inventory
- **Message Bus**: Inter-agent communication system for coordination
- **Mesa Framework**: Discrete-event simulation with random activation

### Graph Database Integration
- **Neo4j** for storing and querying relationship networks
- Author-Book-Customer relationship graphs
- Purchase history tracking
- Complex graph queries for analytics

### Interactive Dashboard
- **Real-time visualization** of simulation state
- **Manual controls** for forcing actions (purchases, restocks, adding agents)
- **Activity logs** and message bus monitoring
- **Charts and metrics** for inventory, orders, and stock levels
- **Adjustable simulation speed** with start/stop controls

## 🛠️ Technology Stack

- **Python 3.x**
- **owlready2**: OWL ontology manipulation and reasoning
- **Mesa**: Agent-based modeling framework
- **Neo4j**: Graph database (with `neo4j` Python driver)
- **Streamlit**: Interactive web dashboard
- **Pandas**: Data manipulation and CSV processing
- **Plotly**: Interactive visualizations

## 📋 Prerequisites

1. **Python 3.8+** installed
2. **Neo4j Database** running locally on `neo4j://127.0.0.1:7687`
   - Default credentials: `neo4j` / `YourPassword` (update in code if different)
3. **Java Runtime** (required for Pellet reasoner)
4. **GoodReads Dataset**: `GoodReads_100k_books.csv` in project root

## 🚀 Installation

1. **Clone the repository**
```bash
git clone https://github.com/Lilvamp237/Bookstore-Management-System-with-Ontology-and-Multi-Agent-Simulation.git
cd Bookstore-Management-System-with-Ontology-and-Multi-Agent-Simulation
```

2. **Install required packages**
```bash
pip install owlready2 mesa neo4j streamlit pandas plotly
```

3. **Start Neo4j database**
```bash
# Make sure Neo4j is running on localhost:7687
# Update credentials in the code if necessary
```

4. **Download the dataset**
- Place `GoodReads_100k_books.csv` in the project root directory

## 📖 Usage

### Running the Jupyter Notebook Simulation

```bash
jupyter notebook BookStoreSimulation---Correct.ipynb
```

Run all cells to:
1. Load the OWL ontology
2. Connect to Neo4j
3. Populate the knowledge base from the CSV dataset
4. Execute the multi-agent simulation
5. View detailed activity logs and statistics

### Running the Streamlit Dashboard

```bash
streamlit run dashboard.py
```

The dashboard provides:
- **Overview Tab**: Key metrics and distribution charts
- **Inventory Tab**: Real-time stock levels with filtering
- **Orders Tab**: Purchase history and customer activity
- **Activity Log Tab**: Timestamped simulation events
- **Message Bus Tab**: Inter-agent communication monitoring

### Dashboard Controls

- **Speed Slider**: Adjust simulation speed (0.1 - 5.0 steps/second)
- **Start/Stop**: Control simulation execution
- **Force Purchase**: Manually trigger a customer purchase
- **Manual Restock**: Manually restock a book
- **Add Customer/Employee**: Add new agents during runtime
- **Reset Simulation**: Clear all data and restart

## 🏗️ Architecture

### Ontology Structure (`bookstore.owl`)

**Classes:**
- `Book`: ISBN, title, author, genre, description, rating, page count, format
- `Author`: Name
- `Customer`: CustomerID, name
- `Employee`: EmployeeID, name
- `Inventory`: Corresponds to book, price, quantity, restock threshold
- `Order`: OrderID, contains book, purchased by customer
- `NeedsRestocking`: Marker class for low-stock items

**Key Properties:**
- Object Properties: `hasAuthor`, `correspondsToBook`, `purchasedBy`, `containsBook`
- Data Properties: `hasTitle`, `hasISBN`, `availableQuantity`, `restockThreshold`, `hasPrice`

**SWRL Rule Example:**
```
Inventory(?i) ∧ availableQuantity(?i, ?q) ∧ restockThreshold(?i, ?t) ∧ lessThan(?q, ?t) 
→ NeedsRestocking(?i)
```

### Agent Behavior

**CustomerAgent:**
- 50% chance of purchasing each step
- Selects random available inventory
- Creates order in ontology and Neo4j

**EmployeeAgent:**
- Monitors `NeedsRestocking` class (inferred by reasoner)
- Restocks items by adding 10 units
- Removes `NeedsRestocking` classification after restocking
- Broadcasts restock completion messages

### Data Flow

```
CSV Dataset → OWL Ontology → Mesa Agents → Neo4j Graph
                    ↓                ↓
              SWRL Reasoning   Activity Logs
                    ↓                ↓
            Streamlit Dashboard ← Visualization
```

## 📊 Sample Output

```
STEP 1/20
--------------------------------------------------------------------------------
  🛒 Customer Alice purchased 'The Great Gatsby'
Employee Charlie restocked 'To Kill a Mockingbird' (Stock: 2 → 12)

Stats: Total Stock: 487 | Orders: 1 | Low Stock Items: 3
```

## 🧪 Testing & Validation

The system includes:
- **Reasoner validation**: Checks for ontology consistency
- **Error handling**: Graceful degradation if reasoning fails
- **Manual controls**: Test individual agent actions
- **Activity logging**: Complete audit trail of all actions

## 🤝 Contributing

Contributions are welcome! Areas for enhancement:
- Additional SWRL rules for business logic
- More sophisticated agent behaviors
- Advanced Neo4j analytics queries
- Machine learning integration for demand prediction
- REST API for external integrations

## 📝 License

This project is open source and available under the MIT License.

**For Educational Purposes Only**: This project is intended for educational and academic purposes only. It is designed to demonstrate the integration of semantic web technologies, multi-agent systems, and graph databases. The system should not be used for commercial applications without proper modifications and considerations.

## 👨‍💻 Author

- GitHub: [@Lilvamp237](https://github.com/Lilvamp237)

## 🙏 Acknowledgments

- **GoodReads** for the book dataset
- **owlready2** for OWL manipulation in Python
- **Mesa** for the agent-based modeling framework
- **Neo4j** for graph database capabilities

## 📚 References

- [OWL 2 Web Ontology Language](https://www.w3.org/TR/owl2-overview/)
- [SWRL: A Semantic Web Rule Language](https://www.w3.org/Submission/SWRL/)
- [Mesa: Agent-based modeling in Python](https://mesa.readthedocs.io/)
- [Neo4j Graph Database](https://neo4j.com/docs/)
- [GoodReads 100k Books Dataset](https://www.kaggle.com/datasets/mdhamani/goodreads-books-100k) on Kaggle

---

**Note**: Make sure to update Neo4j credentials in both `dashboard.py` and the Jupyter notebook before running the simulation.
