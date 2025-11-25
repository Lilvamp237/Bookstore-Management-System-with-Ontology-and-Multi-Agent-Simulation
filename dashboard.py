# Streamlit Dashboard for Bookstore Simulation
import streamlit as st
import pandas as pd
import random
import time
from owlready2 import *
from mesa import Agent, Model
from mesa.time import RandomActivation
from neo4j import GraphDatabase
import plotly.express as px
import plotly.graph_objects as go


# Page Configuration
st.set_page_config(
    page_title="Bookstore Simulation Dashboard",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded"
)

class MessageBus:
    """A simple message bus for agent communication."""
    def __init__(self):
        self.messages = []
    
    def send(self, sender, recipient, message_type, content):
        """Send a message from one agent to another."""
        self.messages.append({
            'timestamp': time.time(),
            'from': sender,
            'to': recipient,
            'type': message_type,
            'content': content
        })
    
    def get_messages_for(self, recipient):
        """Get all messages for a specific recipient and remove them from the bus."""
        msgs = [m for m in self.messages if m['to'] == recipient]
        self.messages = [m for m in self.messages if m['to'] != recipient]
        return msgs
    
    def broadcast(self, sender, message_type, content):
        """Broadcast a message to all agents."""
        self.messages.append({
            'timestamp': time.time(),
            'from': sender,
            'to': 'ALL',
            'type': message_type,
            'content': content
        })
    
    def get_all_messages(self):
        """Get all messages (for logging/debugging)."""
        return self.messages


class CustomerAgent(Agent):
    """An agent representing a customer."""
    def __init__(self, unique_id, model, ontology_individual):
        super().__init__(unique_id, model)
        self.ontology_individual = ontology_individual

    def step(self):
        # Check for messages
        messages = self.model.message_bus.get_messages_for(self.unique_id)
        
        if random.random() < 0.5:
            available_inventory = [inv for inv in self.model.ontology.Inventory.instances() 
                                   if inv.availableQuantity > 0]
            if available_inventory:
                chosen_inventory = random.choice(available_inventory)
                self.model.purchase_book(self, chosen_inventory)
                book_obj = chosen_inventory.correspondsToBook[0] if chosen_inventory.correspondsToBook else None
                book_title = book_obj.hasTitle if book_obj else "Unknown"
                
                # Send message to message bus about purchase
                self.model.message_bus.broadcast(
                    self.unique_id, 
                    'PURCHASE', 
                    f"Customer {self.ontology_individual.name} purchased '{book_title}'"
                )
                
                return f"Customer {self.ontology_individual.name} purchased '{book_title}'"
        return None


class EmployeeAgent(Agent):
    """An employee agent that acts on inferences from the SWRL reasoner."""
    def __init__(self, unique_id, model, ontology_individual):
        super().__init__(unique_id, model)
        self.ontology_individual = ontology_individual
    
    def step(self):
        messages = []
        
        # Check for restock request messages
        msg_requests = self.model.message_bus.get_messages_for(self.unique_id)
        for msg in msg_requests:
            if msg['type'] == 'RESTOCK_REQUEST':
                messages.append(f"Employee {self.ontology_individual.name} received restock request")
        
        # First check for items marked by reasoner
        for inv in list(self.model.ontology.NeedsRestocking.instances()):
            restock_amount = 10
            book_obj = inv.correspondsToBook[0] if inv.correspondsToBook else None
            book_title = book_obj.hasTitle if book_obj else "Unknown"
            old_stock = inv.availableQuantity
            # Ensure integer type
            inv.availableQuantity = int(old_stock) + restock_amount
            inv.is_a.remove(self.model.ontology.NeedsRestocking)
            
            msg = f"Employee {self.ontology_individual.name} restocked '{book_title}'. Stock: {old_stock} → {int(old_stock) + restock_amount}"
            messages.append(msg)
            
            # Broadcast restock completion
            self.model.message_bus.broadcast(self.unique_id, 'RESTOCK_COMPLETE', msg)
        
        # Fallback: Manually check for low stock items if reasoner isn't working
        if not messages:
            low_stock_items = [inv for inv in self.model.ontology.Inventory.instances() 
                              if inv.availableQuantity <= inv.restockThreshold]
            if low_stock_items:
                # Pick one random item to restock
                import random
                inv = random.choice(low_stock_items)
                restock_amount = 10
                book_obj = inv.correspondsToBook[0] if inv.correspondsToBook else None
                book_title = book_obj.hasTitle if book_obj else "Unknown"
                old_stock = inv.availableQuantity
                inv.availableQuantity = int(old_stock) + restock_amount
                
                msg = f"Employee {self.ontology_individual.name} restocked '{book_title}'. Stock: {old_stock} → {int(old_stock) + restock_amount}"
                messages.append(msg)
                
                # Broadcast restock completion
                self.model.message_bus.broadcast(self.unique_id, 'RESTOCK_COMPLETE', msg)
        
        return messages if messages else None


class BookstoreModel(Model):
    """The main model for the bookstore simulation."""
    def __init__(self, ontology, neo4j_driver):
        super().__init__()
        self.ontology = ontology
        self.neo4j_driver = neo4j_driver
        self.schedule = RandomActivation(self)
        self.message_bus = MessageBus()  # Initialize message bus
        self.order_count = 0
        self.step_count = 0
        self.activity_log = []
        self.next_id = 0
        
        for customer_individual in self.ontology.Customer.instances():
            agent = CustomerAgent(self.next_id, self, customer_individual)
            self.schedule.add(agent)
            self.next_id += 1

        for employee_individual in self.ontology.Employee.instances():
            agent = EmployeeAgent(self.next_id, self, employee_individual)
            self.schedule.add(agent)
            self.next_id += 1

    def purchase_book(self, customer_agent, inventory_individual):
        # Decrement quantity (ensure it's an int)
        current_qty = inventory_individual.availableQuantity
        inventory_individual.availableQuantity = int(current_qty) - 1
        
        self.order_count += 1
        with self.ontology:
            order = self.ontology.Order(
                orderID=f"ORD_{self.order_count}",
                containsBook=[inventory_individual.correspondsToBook[0]],
                purchasedBy=[customer_agent.ontology_individual]
            )
        
        customer_name = customer_agent.ontology_individual.name
        book_obj = inventory_individual.correspondsToBook[0] if inventory_individual.correspondsToBook else None
        book_title = book_obj.hasTitle if book_obj else "Unknown"
        with self.neo4j_driver.session() as session:
            session.run("""
                MERGE (c:Customer {name: $c_name})
                MERGE (b:Book {title: $b_title})
                MERGE (c)-[r:PURCHASED]->(b)
                """, c_name=customer_name, b_title=book_title)

    def step(self):
        """Execute one step of the model."""
        self.step_count += 1
        
        # Run the reasoner (with error handling)
        try:
            with self.ontology:
                sync_reasoner_pellet(infer_property_values=True, infer_data_property_values=True)
        except Exception as e:
            # Log reasoning errors but continue simulation
            print(f"Warning: Reasoner error at step {self.step_count}: {e}")
            # Continue without reasoning - agents can still work
        
        # Execute all agents and collect activity
        step_activities = []
        for agent in self.schedule.agents:
            result = agent.step()
            if result:
                if isinstance(result, list):
                    step_activities.extend(result)
                else:
                    step_activities.append(result)
        
        self.activity_log.extend(step_activities)
        return step_activities

    def manual_purchase(self, customer_name=None):
        """Manually trigger a purchase by a random or specific customer."""
        customers = list(self.ontology.Customer.instances())
        if customer_name:
            customer_individual = next((c for c in customers if c.name == customer_name), None)
        else:
            customer_individual = random.choice(customers) if customers else None
        
        if customer_individual:
            customer_agent = next((a for a in self.schedule.agents 
                                   if isinstance(a, CustomerAgent) and 
                                   a.ontology_individual == customer_individual), None)
            
            if customer_agent:
                available_inventory = [inv for inv in self.ontology.Inventory.instances() 
                                       if inv.availableQuantity > 0]
                if available_inventory:
                    chosen_inventory = random.choice(available_inventory)
                    self.purchase_book(customer_agent, chosen_inventory)
                    book_obj = chosen_inventory.correspondsToBook[0] if chosen_inventory.correspondsToBook else None
                    book_title = book_obj.hasTitle if book_obj else "Unknown"
                    return f"Manual: Customer {customer_individual.name} purchased '{book_title}'"
        return "No customers or inventory available for purchase."

    def manual_restock(self, book_title=None):
        """Manually restock a random or specific book."""
        inventory_list = list(self.ontology.Inventory.instances())
        if not inventory_list:
            return "No inventory available to restock."
        
        if book_title:
            inventory = next((inv for inv in inventory_list 
                              if inv.correspondsToBook and 
                              inv.correspondsToBook[0].hasTitle == book_title), None)
        else:
            inventory = random.choice(inventory_list)
        
        if inventory:
            restock_amount = 10
            old_stock = inventory.availableQuantity
            # Ensure integer type
            inventory.availableQuantity = int(old_stock) + restock_amount
            book_obj = inventory.correspondsToBook[0] if inventory.correspondsToBook else None
            book_title_str = book_obj.hasTitle if book_obj else "Unknown"
            return f"Manual: Restocked '{book_title_str}'. Stock: {old_stock} → {int(old_stock) + restock_amount}"
        return "No inventory to restock."

    def add_customer(self):
        """Add a new customer to the simulation."""
        customer_count = len(list(self.ontology.Customer.instances()))
        new_id = f"C{str(customer_count + 1).zfill(3)}"
        names = ["David", "Emma", "Frank", "Grace", "Henry", "Ivy", "Jack", "Kate"]
        new_name = random.choice(names)
        
        with self.ontology:
            new_customer = self.ontology.Customer(name=new_name, customerID=new_id)
        
        new_agent = CustomerAgent(self.next_id, self, new_customer)
        self.schedule.add(new_agent)
        self.next_id += 1
        return f"Added new customer: {new_name} (ID: {new_id})"
    
    def add_employee(self):
        """Add a new employee to the simulation."""
        employee_count = len(list(self.ontology.Employee.instances()))
        new_id = f"E{str(employee_count + 1).zfill(3)}"
        names = ["Daniel", "Eva", "Felix", "Gina", "Hugo", "Iris", "Jake", "Kelly"]
        new_name = random.choice(names)
        
        with self.ontology:
            new_employee = self.ontology.Employee(name=new_name, employeeID=new_id)
        
        new_agent = EmployeeAgent(self.next_id, self, new_employee)
        self.schedule.add(new_agent)
        self.next_id += 1
        return f"Added new employee: {new_name} (ID: {new_id})"

@st.cache_resource
def initialize_simulation():
    """Initialize the ontology, Neo4j, and model (cached to avoid reloading)."""
    
    # Load ontology
    onto = get_ontology("bookstore.owl").load()
    
    # Verify ontology classes exist
    st.info(f"Ontology classes found: {[cls.name for cls in onto.classes()]}")
    
    with onto:
        class NeedsRestocking(Thing):
            pass
    
    # Connect to Neo4j
    URI = "neo4j://127.0.0.1:7687"
    AUTH = ("neo4j", "YourPassword")  # Update with your actual password
    driver = GraphDatabase.driver(URI, auth=AUTH)
    
    # Clear database
    with driver.session() as session:
        session.run("MATCH (n) DETACH DELETE n")
    
    # Load dataset
    try:
        df = pd.read_csv("GoodReads_100k_books.csv", encoding="utf-8")
        sample_df = df.sample(n=100, random_state=42)
        st.info(f"Loaded {len(sample_df)} books from dataset")
        
        with onto:
            cust1 = onto.Customer(name="Alice", customerID="C001")
            cust2 = onto.Customer(name="Bob", customerID="C002")
            emp1 = onto.Employee(name="Charlie", employeeID="E001")
            
            authors_cache = {}
            
            inventory_count = 0
            books_attempted = 0
            for index, row in sample_df.iterrows():
                books_attempted += 1
                try:
                    if pd.isna(row['title']) or pd.isna(row['author']):
                        continue
                    
                    author_name = row['author']
                    if author_name not in authors_cache:
                        authors_cache[author_name] = onto.Author(name=author_name)
                    author_individual = authors_cache[author_name]
                    
                    isbn_val = str(row['isbn13']) if not pd.isna(row['isbn13']) else str(row['isbn'])
                    
                    # Create book
                    book = onto.Book()
                    book.hasTitle = row['title']
                    book.hasAuthor = [author_individual] 
                    # Extract first genre from comma-separated list
                    genre_str = row['genre'] if not pd.isna(row['genre']) else "Unknown"
                    first_genre = genre_str.split(',')[0].strip() if genre_str != "Unknown" else "Unknown"
                    book.hasGenre = [first_genre]
                    book.hasISBN = isbn_val
                    book.hasDescription = row['desc'] if not pd.isna(row['desc']) else "No description available."
                    
                    if not pd.isna(row['pages']):
                        book.hasPageCount = int(row['pages'])
                    if not pd.isna(row['rating']):
                        book.hasRating = float(row['rating'])
                    if not pd.isna(row['bookformat']):
                        book.hasFormat = row['bookformat']
                    
                    # Create inventory
                    price = round(random.uniform(9.99, 39.99), 2)
                    stock = random.randint(2, 10)
                    threshold = random.randint(1, 3)
                    
                    inv = onto.Inventory()
                    inv.correspondsToBook = [book]
                    inv.hasPrice = price
                    inv.availableQuantity = stock
                    inv.restockThreshold = threshold
                    inventory_count += 1
                        
                except Exception as e:
                    st.error(f"Error creating book/inventory: {e}")
                    st.write(f"Row data: title={row.get('title', 'N/A')}, author={row.get('author', 'N/A')}")
                    import traceback
                    st.code(traceback.format_exc())
                    continue
        
        # Count what we created
        books_created = len(list(onto.Book.instances()))
        inventory_created = len(list(onto.Inventory.instances()))
        st.success(f"✅ Created {books_created} books and {inventory_created} inventory items")
        
        # Populate Neo4j
        for inv in onto.Inventory.instances():
            book = inv.correspondsToBook[0]
            author = book.hasAuthor[0]
            with driver.session() as session:
                session.run("""
                    MERGE (a:Author {name: $author_name})
                    MERGE (b:Book {title: $title})
                    ON CREATE SET 
                        b.genre = $genre, 
                        b.price = $price, 
                        b.isbn = $isbn,
                        b.rating = $rating
                    MERGE (a)-[:WROTE]->(b)
                    """, 
                    author_name=author.name,
                    title=book.hasTitle, 
                    genre=book.hasGenre[0] if book.hasGenre else "Unknown",
                    price=inv.hasPrice,
                    isbn=book.hasISBN,
                    rating=book.hasRating
                )
    
    except Exception as e:
        st.error(f"Error loading dataset: {e}")
        return None, None, None
    
    # Create model
    model = BookstoreModel(ontology=onto, neo4j_driver=driver)
    
    return onto, driver, model


def get_inventory_data(onto):
    """Extract current inventory state as a DataFrame."""
    data = []
    try:
        inventory_list = list(onto.Inventory.instances())
        
        for idx, inv in enumerate(inventory_list):
            try:
                book = inv.correspondsToBook[0] if inv.correspondsToBook else None
                if not book:
                    continue
                    
                data.append({
                    'Title': book.hasTitle if book.hasTitle else "No title",
                    'Author': book.hasAuthor[0].name if book.hasAuthor else "Unknown",
                    'Genre': book.hasGenre[0] if book.hasGenre else "Unknown",
                    'Price': f"${inv.hasPrice:.2f}" if inv.hasPrice else "$0.00",
                    'Stock': inv.availableQuantity if inv.availableQuantity is not None else 0,
                    'Threshold': inv.restockThreshold if inv.restockThreshold else 0,
                    'Status': '⚠️ Low' if (inv.availableQuantity or 0) <= (inv.restockThreshold or 0) else '✅ OK'
                })
            except Exception as e:
                st.warning(f"Error processing inventory item {idx}: {e}")
                continue
    except Exception as e:
        st.error(f"Error getting inventory data: {e}")
    
    return pd.DataFrame(data)


def get_orders_data(onto):
    """Extract orders as a DataFrame."""
    data = []
    for order in onto.Order.instances():
        data.append({
            'Order ID': order.orderID,
            'Customer': order.purchasedBy[0].name,
            'Book': order.containsBook[0].hasTitle
        })
    return pd.DataFrame(data)

def main():
    st.title("📚 Bookstore Multi-Agent Simulation Dashboard")
    st.markdown("Real-time visualization of autonomous agents managing a bookstore")
    
    # Initialize simulation
    if 'initialized' not in st.session_state:
        with st.spinner("Initializing simulation... This may take a moment."):
            onto, driver, model = initialize_simulation()
            if onto and driver and model:
                st.session_state.onto = onto
                st.session_state.driver = driver
                st.session_state.model = model
                st.session_state.initialized = True
                st.session_state.running = False
                st.session_state.step_count = 0
                st.session_state.activity_log = []
                st.success("✅ Simulation initialized successfully!")
            else:
                st.error("Failed to initialize simulation.")
                return
    
    # Sidebar controls
    st.sidebar.header("⚙️ Simulation Controls")
    
    # Speed control
    speed = st.sidebar.slider(
        "Simulation Speed (steps per second)",
        min_value=0.1,
        max_value=5.0,
        value=1.0,
        step=0.1
    )
    delay = 1.0 / speed
    
    # Start/Stop buttons
    col1, col2 = st.sidebar.columns(2)
    with col1:
        if st.button("▶️ Start", use_container_width=True):
            st.session_state.running = True
    with col2:
        if st.button("⏸️ Stop", use_container_width=True):
            st.session_state.running = False
    
    if st.sidebar.button("🔄 Reset Simulation", use_container_width=True):
        st.cache_resource.clear()
        for key in list(st.session_state.keys()):
            del st.session_state[key]
        st.rerun()
    
    st.sidebar.divider()
    
    # Manual action buttons
    st.sidebar.header("🎮 Manual Actions")
    
    if st.sidebar.button("🛒 Force Purchase", use_container_width=True):
        result = st.session_state.model.manual_purchase()
        st.session_state.activity_log.append(result)
        st.sidebar.success(result)
    
    if st.sidebar.button("📦 Manual Restock", use_container_width=True):
        result = st.session_state.model.manual_restock()
        st.session_state.activity_log.append(result)
        st.sidebar.success(result)
    
    if st.sidebar.button("👤 Add New Customer", use_container_width=True):
        result = st.session_state.model.add_customer()
        st.session_state.activity_log.append(result)
        st.sidebar.success(result)
    
    if st.sidebar.button("👔 Add New Employee", use_container_width=True):
        result = st.session_state.model.add_employee()
        st.session_state.activity_log.append(result)
        st.sidebar.success(result)
    
    st.sidebar.divider()
    st.sidebar.metric("Current Step", st.session_state.model.step_count)
    st.sidebar.metric("Total Orders", st.session_state.model.order_count)
    
    # Debug info
    with st.sidebar.expander("🔍 Debug Info"):
        st.write(f"Books: {len(list(st.session_state.onto.Book.instances()))}")
        st.write(f"Inventory: {len(list(st.session_state.onto.Inventory.instances()))}")
        st.write(f"Customers: {len(list(st.session_state.onto.Customer.instances()))}")
        st.write(f"Employees: {len(list(st.session_state.onto.Employee.instances()))}")
        st.write(f"Orders: {len(list(st.session_state.onto.Order.instances()))}")
    
    # Main dashboard layout
    tab1, tab2, tab3, tab4, tab5 = st.tabs(["📊 Overview", "📦 Inventory", "🛍️ Orders", "📝 Activity Log", "📨 Message Bus"])
    
    with tab1:
        # Key metrics
        col1, col2, col3, col4 = st.columns(4)
        
        total_books = len(list(st.session_state.onto.Book.instances()))
        total_inventory = len(list(st.session_state.onto.Inventory.instances()))
        low_stock_count = sum(1 for inv in st.session_state.onto.Inventory.instances() 
                              if inv.availableQuantity <= inv.restockThreshold)
        total_customers = len(list(st.session_state.onto.Customer.instances()))
        
        col1.metric("📚 Total Books", total_books)
        col2.metric("📦 Inventory Items", total_inventory)
        col3.metric("⚠️ Low Stock Items", low_stock_count)
        col4.metric("👥 Customers", total_customers)
        
        st.divider()
        
        # Inventory distribution chart
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("Stock Level Distribution")
            inventory_df = get_inventory_data(st.session_state.onto)
            if not inventory_df.empty:
                fig = px.histogram(inventory_df, x='Stock', nbins=20, 
                                   title="Distribution of Stock Levels")
                st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            st.subheader("Genre Distribution")
            if not inventory_df.empty:
                genre_counts = inventory_df['Genre'].value_counts().head(10)
                fig = px.pie(values=genre_counts.values, names=genre_counts.index,
                             title="Top 10 Genres")
                st.plotly_chart(fig, use_container_width=True)
    
    with tab2:
        st.subheader("📦 Current Inventory Status")
        inventory_df = get_inventory_data(st.session_state.onto)
        
        # Filter options
        col1, col2 = st.columns([1, 3])
        with col1:
            show_low_stock = st.checkbox("Show only low stock items", value=False)
        
        if show_low_stock and not inventory_df.empty:
            inventory_df = inventory_df[inventory_df['Status'] == '⚠️ Low']
        
        st.dataframe(inventory_df, use_container_width=True, height=400)
        
        # Stock levels chart
        st.subheader("Stock Levels by Book")
        if not inventory_df.empty:
            # Get the full inventory data again if we filtered
            full_inventory_df = get_inventory_data(st.session_state.onto)
            chart_df = full_inventory_df.sort_values('Stock').head(20)
            fig = px.bar(chart_df, x='Stock', y='Title', orientation='h',
                         title="Lowest 20 Stock Items",
                         color='Stock',
                         color_continuous_scale='RdYlGn')
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No inventory data available.")
    
    with tab3:
        st.subheader("🛍️ Order History")
        orders_df = get_orders_data(st.session_state.onto)
        
        if not orders_df.empty:
            st.dataframe(orders_df, use_container_width=True, height=400)
            
            # Customer purchase analysis
            col1, col2 = st.columns(2)
            with col1:
                customer_counts = orders_df['Customer'].value_counts()
                fig = px.bar(customer_counts, title="Purchases by Customer")
                st.plotly_chart(fig, use_container_width=True)
            
            with col2:
                st.metric("Total Orders", len(orders_df))
                st.metric("Unique Customers", orders_df['Customer'].nunique())
                st.metric("Unique Books Sold", orders_df['Book'].nunique())
        else:
            st.info("No orders yet. Start the simulation or use 'Force Purchase' to create orders.")
    
    with tab4:
        st.subheader("📝 Activity Log")
        
        # Display recent activities
        if st.session_state.model.activity_log:
            # Show last 50 activities
            recent_activities = st.session_state.model.activity_log[-50:]
            for i, activity in enumerate(reversed(recent_activities)):
                st.text(f"[{len(st.session_state.model.activity_log) - i}] {activity}")
        else:
            st.info("No activity yet. Start the simulation to see agent actions.")
        
        if st.button("Clear Log"):
            st.session_state.model.activity_log = []
            st.rerun()
    
    with tab5:
        st.subheader("📨 Message Bus Activity")
        st.markdown("*Real-time inter-agent communication*")
        
        # Display all messages in the message bus
        all_messages = st.session_state.model.message_bus.get_all_messages()
        
        if all_messages:
            # Show last 50 messages
            recent_messages = all_messages[-50:]
            
            for i, msg in enumerate(reversed(recent_messages)):
                msg_time = time.strftime('%H:%M:%S', time.localtime(msg['timestamp']))
                msg_from = msg['from']
                msg_to = msg['to']
                msg_type = msg['type']
                msg_content = msg['content']
                
                # Color code by message type
                if msg_type == 'PURCHASE':
                    emoji = "🛒"
                    color = "blue"
                elif msg_type == 'RESTOCK_REQUEST':
                    emoji = "⚠️"
                    color = "orange"
                elif msg_type == 'RESTOCK_COMPLETE':
                    emoji = "✅"
                    color = "green"
                else:
                    emoji = "📝"
                    color = "gray"
                
                with st.container():
                    col1, col2 = st.columns([1, 10])
                    with col1:
                        st.markdown(f":{color}[{emoji}]")
                    with col2:
                        st.markdown(f"**{msg_time}** | From: `Agent {msg_from}` → To: `{msg_to}` | Type: `{msg_type}`")
                        st.caption(msg_content)
                    st.divider()
            
            # Statistics
            st.subheader("📊 Message Statistics")
            col1, col2, col3 = st.columns(3)
            
            purchase_count = sum(1 for m in all_messages if m['type'] == 'PURCHASE')
            restock_req_count = sum(1 for m in all_messages if m['type'] == 'RESTOCK_REQUEST')
            restock_complete_count = sum(1 for m in all_messages if m['type'] == 'RESTOCK_COMPLETE')
            
            col1.metric("🛒 Purchase Messages", purchase_count)
            col2.metric("⚠️ Restock Requests", restock_req_count)
            col3.metric("✅ Restocks Complete", restock_complete_count)
            
        else:
            st.info("No messages yet. Start the simulation to see agent communication.")
        
        if st.button("Clear Messages"):
            st.session_state.model.message_bus.messages = []
            st.rerun()
    
    # Auto-run simulation
    if st.session_state.running:
        time.sleep(delay)
        activities = st.session_state.model.step()
        st.rerun()


if __name__ == "__main__":
    main()
