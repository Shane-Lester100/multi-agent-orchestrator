import pandas as pd
import numpy as np
import os
import json
import sys
import time
import dotenv
import ast
import asyncio
from pprint import pprint
from datetime import date
from sqlalchemy.sql import text
from datetime import datetime, timedelta
from typing import Dict, List, Union, TypeVar, Any, Optional, Union, Callable
from abc import ABC, abstractmethod
from sqlalchemy import create_engine, Engine
from pydantic import BaseModel, ValidationError
from smolagents import ToolCallingAgent, OpenAIServerModel, tool

log_file = open("output.txt", "w")
sys.stdout = log_file
sys.stderr = log_file



# Create an SQLite database
db_engine = create_engine("sqlite:///munder_difflin.db")

# List containing the different kinds of papers 
paper_supplies = [
    # Paper Types (priced per sheet unless specified)
    {"item_name": "A4 paper",                         "category": "paper",        "unit_price": 0.05},
    {"item_name": "Letter-sized paper",              "category": "paper",        "unit_price": 0.06},
    {"item_name": "Cardstock",                        "category": "paper",        "unit_price": 0.15},
    {"item_name": "Colored paper",                    "category": "paper",        "unit_price": 0.10},
    {"item_name": "Glossy paper",                     "category": "paper",        "unit_price": 0.20},
    {"item_name": "Matte paper",                      "category": "paper",        "unit_price": 0.18},
    {"item_name": "Recycled paper",                   "category": "paper",        "unit_price": 0.08},
    {"item_name": "Eco-friendly paper",               "category": "paper",        "unit_price": 0.12},
    {"item_name": "Poster paper",                     "category": "paper",        "unit_price": 0.25},
    {"item_name": "Banner paper",                     "category": "paper",        "unit_price": 0.30},
    {"item_name": "Kraft paper",                      "category": "paper",        "unit_price": 0.10},
    {"item_name": "Construction paper",               "category": "paper",        "unit_price": 0.07},
    {"item_name": "Wrapping paper",                   "category": "paper",        "unit_price": 0.15},
    {"item_name": "Glitter paper",                    "category": "paper",        "unit_price": 0.22},
    {"item_name": "Decorative paper",                 "category": "paper",        "unit_price": 0.18},
    {"item_name": "Letterhead paper",                 "category": "paper",        "unit_price": 0.12},
    {"item_name": "Legal-size paper",                 "category": "paper",        "unit_price": 0.08},
    {"item_name": "Crepe paper",                      "category": "paper",        "unit_price": 0.05},
    {"item_name": "Photo paper",                      "category": "paper",        "unit_price": 0.25},
    {"item_name": "Uncoated paper",                   "category": "paper",        "unit_price": 0.06},
    {"item_name": "Butcher paper",                    "category": "paper",        "unit_price": 0.10},
    {"item_name": "Heavyweight paper",                "category": "paper",        "unit_price": 0.20},
    {"item_name": "Standard copy paper",              "category": "paper",        "unit_price": 0.04},
    {"item_name": "Bright-colored paper",             "category": "paper",        "unit_price": 0.12},
    {"item_name": "Patterned paper",                  "category": "paper",        "unit_price": 0.15},

    # Product Types (priced per unit)
    {"item_name": "Paper plates",                     "category": "product",      "unit_price": 0.10},  # per plate
    {"item_name": "Paper cups",                       "category": "product",      "unit_price": 0.08},  # per cup
    {"item_name": "Paper napkins",                    "category": "product",      "unit_price": 0.02},  # per napkin
    {"item_name": "Disposable cups",                  "category": "product",      "unit_price": 0.10},  # per cup
    {"item_name": "Table covers",                     "category": "product",      "unit_price": 1.50},  # per cover
    {"item_name": "Envelopes",                        "category": "product",      "unit_price": 0.05},  # per envelope
    {"item_name": "Sticky notes",                     "category": "product",      "unit_price": 0.03},  # per sheet
    {"item_name": "Notepads",                         "category": "product",      "unit_price": 2.00},  # per pad
    {"item_name": "Invitation cards",                 "category": "product",      "unit_price": 0.50},  # per card
    {"item_name": "Flyers",                           "category": "product",      "unit_price": 0.15},  # per flyer
    {"item_name": "Party streamers",                  "category": "product",      "unit_price": 0.05},  # per roll
    {"item_name": "Decorative adhesive tape (washi tape)", "category": "product", "unit_price": 0.20},  # per roll
    {"item_name": "Paper party bags",                 "category": "product",      "unit_price": 0.25},  # per bag
    {"item_name": "Name tags with lanyards",          "category": "product",      "unit_price": 0.75},  # per tag
    {"item_name": "Presentation folders",             "category": "product",      "unit_price": 0.50},  # per folder

    # Large-format items (priced per unit)
    {"item_name": "Large poster paper (24x36 inches)", "category": "large_format", "unit_price": 1.00},
    {"item_name": "Rolls of banner paper (36-inch width)", "category": "large_format", "unit_price": 2.50},

    # Specialty papers
    {"item_name": "100 lb cover stock",               "category": "specialty",    "unit_price": 0.50},
    {"item_name": "80 lb text paper",                 "category": "specialty",    "unit_price": 0.40},
    {"item_name": "250 gsm cardstock",                "category": "specialty",    "unit_price": 0.30},
    {"item_name": "220 gsm poster paper",             "category": "specialty",    "unit_price": 0.35},
]


def generate_sample_inventory(paper_supplies: list, coverage: float = 0.4, seed: int = 137) -> pd.DataFrame:
    """
    Generate inventory for exactly a specified percentage of items from the full paper supply list.

    This function randomly selects exactly `coverage` × N items from the `paper_supplies` list,
    and assigns each selected item:
    - a random stock quantity between 200 and 800,
    - a minimum stock level between 50 and 150.

    The random seed ensures reproducibility of selection and stock levels.

    Args:
        paper_supplies (list): A list of dictionaries, each representing a paper item with
                               keys 'item_name', 'category', and 'unit_price'.
        coverage (float, optional): Fraction of items to include in the inventory (default is 0.4, or 40%).
        seed (int, optional): Random seed for reproducibility (default is 137).

    Returns:
        pd.DataFrame: A DataFrame with the selected items and assigned inventory values, including:
                      - item_name
                      - category
                      - unit_price
                      - current_stock
                      - min_stock_level
    """
    # Ensure reproducible random output
    np.random.seed(seed)

    # Calculate number of items to include based on coverage
    num_items = int(len(paper_supplies) * coverage)

    # Randomly select item indices without replacement
    selected_indices = np.random.choice(
        range(len(paper_supplies)),
        size=num_items,
        replace=False
    )

    # Extract selected items from paper_supplies list
    selected_items = [paper_supplies[i] for i in selected_indices]

    # Construct inventory records
    inventory = []
    for item in selected_items:
        inventory.append({
            "item_name": item["item_name"],
            "category": item["category"],
            "unit_price": item["unit_price"],
            "current_stock": np.random.randint(200, 800),  # Realistic stock range
            "min_stock_level": np.random.randint(50, 150)  # Reasonable threshold for reordering
        })

    # Return inventory as a pandas DataFrame
    return pd.DataFrame(inventory)

def init_database(db_engine: Engine, seed: int = 137) -> Engine:    
    """
    Set up the Munder Difflin database with all required tables and initial records.

    This function performs the following tasks:
    - Creates the 'transactions' table for logging stock orders and sales
    - Loads customer inquiries from 'quote_requests.csv' into a 'quote_requests' table
    - Loads previous quotes from 'quotes.csv' into a 'quotes' table, extracting useful metadata
    - Generates a random subset of paper inventory using `generate_sample_inventory`
    - Inserts initial financial records including available cash and starting stock levels

    Args:
        db_engine (Engine): A SQLAlchemy engine connected to the SQLite database.
        seed (int, optional): A random seed used to control reproducibility of inventory stock levels.
                              Default is 137.

    Returns:
        Engine: The same SQLAlchemy engine, after initializing all necessary tables and records.

    Raises:
        Exception: If an error occurs during setup, the exception is printed and raised.
    """
    try:
        # ----------------------------
        # 1. Create an empty 'transactions' table schema
        # ----------------------------
        transactions_schema = pd.DataFrame({
            "id": [],
            "item_name": [],
            "transaction_type": [],  # 'stock_orders' or 'sales'
            "units": [],             # Quantity involved
            "price": [],             # Total price for the transaction
            "transaction_date": [],  # ISO-formatted date
        })
        transactions_schema.to_sql("transactions", db_engine, if_exists="replace", index=False)

        # Set a consistent starting date
        initial_date = datetime(2025, 1, 1).isoformat()

        # ----------------------------
        # 2. Load and initialize 'quote_requests' table
        # ----------------------------
        quote_requests_df = pd.read_csv("quote_requests.csv")
        quote_requests_df["id"] = range(1, len(quote_requests_df) + 1)
        quote_requests_df.to_sql("quote_requests", db_engine, if_exists="replace", index=False)

        # ----------------------------
        # 3. Load and transform 'quotes' table
        # ----------------------------
        quotes_df = pd.read_csv("quotes.csv")
        quotes_df["request_id"] = range(1, len(quotes_df) + 1)
        quotes_df["order_date"] = initial_date

        # Unpack metadata fields (job_type, order_size, event_type) if present
        if "request_metadata" in quotes_df.columns:
            quotes_df["request_metadata"] = quotes_df["request_metadata"].apply(
                lambda x: ast.literal_eval(x) if isinstance(x, str) else x
            )
            quotes_df["job_type"] = quotes_df["request_metadata"].apply(lambda x: x.get("job_type", ""))
            quotes_df["order_size"] = quotes_df["request_metadata"].apply(lambda x: x.get("order_size", ""))
            quotes_df["event_type"] = quotes_df["request_metadata"].apply(lambda x: x.get("event_type", ""))
    
        # Retain only relevant columns
        quotes_df = quotes_df[[
            "request_id",
            "total_amount",
           "quote_explanation",
            "order_date",
            "job_type",
            "order_size",
            "event_type"
        ]]
        quotes_df.to_sql("quotes", db_engine, if_exists="replace", index=False)

        # ----------------------------
        # 4. Generate inventory and seed stock
        # ----------------------------
        inventory_df = generate_sample_inventory(paper_supplies, seed=seed)

        # Seed initial transactions
        initial_transactions = []

        # Add a starting cash balance via a dummy sales transaction
        initial_transactions.append({
            "item_name": None,
            "transaction_type": "sales",
            "units": None,
            "price": 50000.0,
            "transaction_date": initial_date,
        })

        # Add one stock order transaction per inventory item
        for _, item in inventory_df.iterrows():
            initial_transactions.append({
                "item_name": item["item_name"],
                "transaction_type": "stock_orders",
                "units": item["current_stock"],
                "price": item["current_stock"] * item["unit_price"],
                "transaction_date": initial_date,
            })

        # Commit transactions to database
        pd.DataFrame(initial_transactions).to_sql("transactions", db_engine, if_exists="append", index=False)

        # Save the inventory reference table
        inventory_df.to_sql("inventory", db_engine, if_exists="replace", index=False)

        return db_engine

    except Exception as e:
        print(f"Error initializing database: {e}")
        raise

def create_transaction(
    item_name: str,
    transaction_type: str,
    quantity: int,
    price: float,
    date: Union[str, datetime],
) -> int:
    """
    This function records a transaction of type 'stock_orders' or 'sales' with a specified
    item name, quantity, total price, and transaction date into the 'transactions' table of the database.

    Args:
        item_name (str): The name of the item involved in the transaction.
        transaction_type (str): Either 'stock_orders' or 'sales'.
        quantity (int): Number of units involved in the transaction.
        price (float): Total price of the transaction.
        date (str or datetime): Date of the transaction in ISO 8601 format.

    Returns:
        int: The ID of the newly inserted transaction.++

    Raises:
        ValueError: If `transaction_type` is not 'stock_orders' or 'sales'.
        Exception: For other database or execution errors.
    """
    try:
        # Convert datetime to ISO string if necessary
        date_str = date.isoformat() if isinstance(date, datetime) else date

        # Validate transaction type
        if transaction_type not in {"stock_orders", "sales"}:
            raise ValueError("Transaction type must be 'stock_orders' or 'sales'")

        # Prepare transaction record as a single-row DataFrame
        transaction = pd.DataFrame([{
            "item_name": item_name,
            "transaction_type": transaction_type,
            "units": quantity,
            "price": price,
            "transaction_date": date_str,
        }])

        # Insert the record into the database
        transaction.to_sql("transactions", db_engine, if_exists="append", index=False)

        # Fetch and return the ID of the inserted row
        result = pd.read_sql("SELECT last_insert_rowid() as id", db_engine)
        return int(result.iloc[0]["id"])

    except Exception as e:
        print(f"Error creating transaction: {e}")
        raise

def get_all_inventory(as_of_date: str) -> Dict[str, int]:
    """
    Retrieve a snapshot of available inventory as of a specific date.

    This function calculates the net quantity of each item by summing 
    all stock orders and subtracting all sales up to and including the given date.

    Only items with positive stock are included in the result.

    Args:
        as_of_date (str): ISO-formatted date string (YYYY-MM-DD) representing the inventory cutoff.

    Returns:
        Dict[str, int]: A dictionary mapping item names to their current stock levels.
    """
    # SQL query to compute stock levels per item as of the given date
    query = """
        SELECT
            item_name,
            SUM(CASE
                WHEN transaction_type = 'stock_orders' THEN units
                WHEN transaction_type = 'sales' THEN -units
                ELSE 0
            END) as stock
        FROM transactions
        WHERE item_name IS NOT NULL
        AND transaction_date <= :as_of_date
        GROUP BY item_name
        HAVING stock > 0
    """

    # Execute the query with the date parameter
    result = pd.read_sql(query, db_engine, params={"as_of_date": as_of_date})

    # Convert the result into a dictionary {item_name: stock}
    return dict(zip(result["item_name"], result["stock"]))

def get_stock_level(item_name: str, as_of_date: Union[str, datetime]) -> pd.DataFrame:
    """
    Retrieve the stock level of a specific item as of a given date.

    This function calculates the net stock by summing all 'stock_orders' and 
    subtracting all 'sales' transactions for the specified item up to the given date.

    Args:
        item_name (str): The name of the item to look up.
        as_of_date (str or datetime): The cutoff date (inclusive) for calculating stock.

    Returns:
        pd.DataFrame: A single-row DataFrame with columns 'item_name' and 'current_stock'.
    """
    # Convert date to ISO string format if it's a datetime object
    if isinstance(as_of_date, datetime):
        as_of_date = as_of_date.isoformat()

    # SQL query to compute net stock level for the item
    stock_query = """
        SELECT
            item_name,
            COALESCE(SUM(CASE
                WHEN transaction_type = 'stock_orders' THEN units
                WHEN transaction_type = 'sales' THEN -units
                ELSE 0
            END), 0) AS current_stock
        FROM transactions
        WHERE item_name = :item_name
        AND transaction_date <= :as_of_date
    """

    # Execute query and return result as a DataFrame
    return pd.read_sql(
        stock_query,
        db_engine,
        params={"item_name": item_name, "as_of_date": as_of_date},
    )

def get_supplier_delivery_date(input_date_str: str, quantity: int) -> str:
    """
    Estimate the supplier delivery date based on the requested order quantity and a starting date.

    Delivery lead time increases with order size:
        - ≤10 units: same day
        - 11–100 units: 1 day
        - 101–1000 units: 4 days
        - >1000 units: 7 days

    Args:
        input_date_str (str): The starting date in ISO format (YYYY-MM-DD).
        quantity (int): The number of units in the order.

    Returns:
        str: Estimated delivery date in ISO format (YYYY-MM-DD).
    """
    # Debug log (comment out in production if needed)
    #print(f"FUNC (get_supplier_delivery_date): Calculating for qty {quantity} from date string '{input_date_str}'")

    # Attempt to parse the input date
    try:
        input_date_dt = datetime.fromisoformat(input_date_str.split("T")[0])
    except (ValueError, TypeError):
        # Fallback to current date on format error
        print(f"WARN (get_supplier_delivery_date): Invalid date format '{input_date_str}', using today as base.")
        input_date_dt = datetime.now()

    # Determine delivery delay based on quantity
    if quantity <= 10:
        days = 0
    elif quantity <= 100:
        days = 1
    elif quantity <= 1000:
        days = 4
    else:
        days = 7

    # Add delivery days to the starting date
    delivery_date_dt = input_date_dt + timedelta(days=days)

    # Return formatted delivery date
    return delivery_date_dt.strftime("%Y-%m-%d")

def get_cash_balance(as_of_date: Union[str, datetime]) -> float:
    """
    Calculate the current cash balance as of a specified date.

    The balance is computed by subtracting total stock purchase costs ('stock_orders')
    from total revenue ('sales') recorded in the transactions table up to the given date.

    Args:
        as_of_date (str or datetime): The cutoff date (inclusive) in ISO format or as a datetime object.

    Returns:
        float: Net cash balance as of the given date. Returns 0.0 if no transactions exist or an error occurs.
    """
    try:
        # Convert date to ISO format if it's a datetime object
        if isinstance(as_of_date, datetime):
            as_of_date = as_of_date.isoformat()

        # Query all transactions on or before the specified date
        transactions = pd.read_sql(
            "SELECT * FROM transactions WHERE transaction_date <= :as_of_date",
            db_engine,
            params={"as_of_date": as_of_date},
        )

        # Compute the difference between sales and stock purchases
        if not transactions.empty:
            total_sales = transactions.loc[transactions["transaction_type"] == "sales", "price"].sum()
            total_purchases = transactions.loc[transactions["transaction_type"] == "stock_orders", "price"].sum()
            return float(total_sales - total_purchases)

        return 0.0

    except Exception as e:
        print(f"Error getting cash balance: {e}")
        return 0.0


def generate_financial_report(as_of_date: Union[str, datetime]) -> Dict:
    """
    Generate a complete financial report for the company as of a specific date.

    This includes:
    - Cash balance
    - Inventory valuation
    - Combined asset total
    - Itemized inventory breakdown
    - Top 5 best-selling products

    Args:
        as_of_date (str or datetime): The date (inclusive) for which to generate the report.

    Returns:
        Dict: A dictionary containing the financial report fields:
            - 'as_of_date': The date of the report
            - 'cash_balance': Total cash available
            - 'inventory_value': Total value of inventory
            - 'total_assets': Combined cash and inventory value
            - 'inventory_summary': List of items with stock and valuation details
            - 'top_selling_products': List of top 5 products by revenue
    """
    # Normalize date input
    if isinstance(as_of_date, datetime):
        as_of_date = as_of_date.isoformat()

    # Get current cash balance
    cash = get_cash_balance(as_of_date)

    # Get current inventory snapshot
    inventory_df = pd.read_sql("SELECT * FROM inventory", db_engine)
    inventory_value = 0.0
    inventory_summary = []

    # Compute total inventory value and summary by item
    for _, item in inventory_df.iterrows():
        stock_info = get_stock_level(item["item_name"], as_of_date)
        stock = stock_info["current_stock"].iloc[0]
        item_value = stock * item["unit_price"]
        inventory_value += item_value

        inventory_summary.append({
            "item_name": item["item_name"],
            "stock": stock,
            "unit_price": item["unit_price"],
            "value": item_value,
        })

    # Identify top-selling products by revenue
    top_sales_query = """
        SELECT item_name, SUM(units) as total_units, SUM(price) as total_revenue
        FROM transactions
        WHERE transaction_type = 'sales' AND transaction_date <= :date
        GROUP BY item_name
        ORDER BY total_revenue DESC
        LIMIT 5
    """
    top_sales = pd.read_sql(top_sales_query, db_engine, params={"date": as_of_date})
    top_selling_products = top_sales.to_dict(orient="records")

    return {
        "as_of_date": as_of_date,
        "cash_balance": cash,
        "inventory_value": inventory_value,
        "total_assets": cash + inventory_value,
        "inventory_summary": inventory_summary,
        "top_selling_products": top_selling_products,
    }


def search_quote_history(search_terms: List[str], limit: int = 5) -> List[Dict]:
    """
    Retrieve a list of historical quotes that match any of the provided search terms.

    The function searches both the original customer request (from `quote_requests`) and
    the explanation for the quote (from `quotes`) for each keyword. Results are sorted by
    most recent order date and limited by the `limit` parameter.

    Args:
        search_terms (List[str]): List of terms to match against customer requests and explanations.
        limit (int, optional): Maximum number of quote records to return. Default is 5.

    Returns:
        List[Dict]: A list of matching quotes, each represented as a dictionary with fields:
            - original_request
            - total_amount
            - quote_explanation
            - job_type
            - order_size
            - event_type
            - order_date
    """
    conditions = []
    params = {}

    # Build SQL WHERE clause using LIKE filters for each search term
    for i, term in enumerate(search_terms):
        param_name = f"term_{i}"
        conditions.append(
            f"(LOWER(qr.response) LIKE :{param_name} OR "
            f"LOWER(q.quote_explanation) LIKE :{param_name})"
        )
        params[param_name] = f"%{term.lower()}%"

    # Combine conditions; fallback to always-true if no terms provided
    where_clause = " AND ".join(conditions) if conditions else "1=1"

    # Final SQL query to join quotes with quote_requests
    query = f"""
        SELECT
            qr.response AS original_request,
            q.total_amount,
            q.quote_explanation,
            q.job_type,
            q.order_size,
            q.event_type,
            q.order_date
        FROM quotes q
        JOIN quote_requests qr ON q.request_id = qr.id
        WHERE {where_clause}
        ORDER BY q.order_date DESC
        LIMIT {limit}
    """

    # Execute parameterized query
    with db_engine.connect() as conn:
        result = conn.execute(text(query), params)
        return [dict(row._mapping) for row in result]


def get_max_quote_id() -> int:
    """
    Gets the maximum quote id

    Args:

    Returns:
        int: maximum current quote id
    """
    

    # Final SQL query to join quotes with quote_requests
    query = f"""
        SELECT
            MAX(id) as maximum_id
        FROM quote_requests
    """

    # Execute parameterized query
    with db_engine.connect() as conn:
        result = conn.execute(text(query)).fetchone()[0]
    return result

def get_historical_quote_requests(limit: Optional[int] = 500) -> List[Dict]:
    """
    Gets historical quote requests

    Args:
        limit (Optional[int]) : the limit on how many records to return

    Returns:
        List[Dict] : historical quote requests
    """
    

    # Final SQL query to join quotes with quote_requests
    query = f"SELECT * FROM quote_requests LIMIT {limit}"

    # Execute parameterized query
    with db_engine.connect() as conn:
        result = conn.execute(text(query))
    return [dict(row) for row in result.mappings().all()]

#def get_inventory_by_column(columns: List[str]) -> List[Dict]:
    """
    Gets inventory for user defined columns

    Args:
        columns  (List[str]): a list of column names to include in query
    Returns:
        List[Dict] : historical quote requests
    """
    """
    column_str = ", ".join(columns)

    # Final SQL query to join quotes with quote_requests
    query = f"SELECT {column_str} FROM inventory"

    # Execute parameterized query
    with db_engine.connect() as conn:
        result = conn.execute(text(query))
    return [dict(row) for row in result.mappings().all()]
    """

def get_inventory_by_column(columns: List[str], as_of_date: date) -> List[Dict]:
    """
    Gets inventory for user defined columns, with current_stock computed dynamically
    from transaction history as of the provided date.

    Args:
        columns (List[str]): a list of column names to include in query
        as_of_date (date): inventory snapshot date

    Returns:
        List[Dict]: inventory records
    """
    if "current_stock" not in columns:
        raise ValueError("current_stock must be included in columns")

    requested_columns = columns.copy()
    base_columns = [col for col in requested_columns if col != "current_stock"]

    if "item_name" not in base_columns:
        base_columns = ["item_name"] + base_columns

    column_str = ", ".join(base_columns)
    query = f"SELECT {column_str} FROM inventory"

    with db_engine.connect() as conn:
        result = conn.execute(text(query))
        inventory_rows = [dict(row) for row in result.mappings().all()]

    live_inventory = get_all_inventory(as_of_date.isoformat())

    for row in inventory_rows:
        row["current_stock"] = int(live_inventory.get(row["item_name"], 0))

    return [{col: row[col] for col in requested_columns} for row in inventory_rows]




# Load environment settings and set up the model.
dotenv.load_dotenv(".env")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL")
OPENAI_MODEL = os.getenv("OPENAI_MODEL")

# Set up pydantic input / output models

class BaseModelWithSerialization(BaseModel):
    @classmethod
    def deserialize_from_json(cls, data: str):
        return cls.model_validate_json(data)

    def serialize_to_json(self) -> str:
        return self.model_dump_json()

class GenericResponse(BaseModelWithSerialization):
    result: bool
    description: str
    initial_report: Optional[Dict[str, Any]] = None
    new_report: Optional[Dict[str, Any]] = None

class QuoteRequest(BaseModelWithSerialization):
    id: int
    mood: Optional[str] = None
    job: str
    need_size: str
    event: str
    response: str
    request_date: date
    delivery_date: Optional[date] = None
    item_names: Optional[List[Optional[str]]] = None
    quantities: Optional[List[Optional[int]]] = None
    unit_prices: Optional[List[Optional[float]]] = None

class Quote(BaseModel):
    request_id: int
    total_amount: float
    quote_explanation: str
    order_date: date
    job_type: str
    order_size: str
    event_type: str

class InventoryItem(BaseModel):
    item_name: str
    unit_price: float
    current_stock: int
    min_stock_level: int

class InventoryItemList(BaseModel):
    item_list: List[InventoryItem]

    @classmethod
    def deserialize_from_json(cls, data: str) -> "InventoryItemList":
        parsed = json.loads(data)
        return cls(item_list=[InventoryItem(**item) for item in parsed])

    def serialize_to_json(self) -> str:
        return json.dumps([item.model_dump(mode="json") for item in self.item_list])

class SingleSessionState(BaseModel):
    session_id: Optional[int] = None
    quote_request: Optional[QuoteRequest] = None
    quote: Optional[Quote] = None
    inventory_item_list: Optional[InventoryItemList] = []
    order_responses: Optional[List[GenericResponse]] = []
    inventory_responses: Optional[List[GenericResponse]] = []

    def reset(self):
        self.session_id = None
        self.quote_request = None
        self.quote = None
        self.inventory_item_list = []
        self.order_responses = []
        self.inventory_responses = []


class SessionState(BaseModel):
    sessions: Optional[List[SingleSessionState]] = []

"""Set up tools for your agents to use, these should be methods that combine the database functions above
 and apply criteria to them to ensure that the flow of the system is correct."""



# Tools for order agent


@tool
def perform_stock_purchase_for_quote() -> Optional[str]:
    """
    Determines whether additional inventory must be purchased to fulfill the current QuoteRequest
    and executes a stock order if feasible.

    This function:
    - Calculates the required purchase quantities for each item based on requested amounts,
      current stock levels, and minimum stock thresholds
    - Computes the total cost of the required stock purchase
    - Checks if sufficient cash is available to place the order
    - Verifies that supplier delivery timing meets the customer's requested delivery date
    - Executes a stock order transaction if both financial and timing constraints are satisfied

    The function operates on the active QuoteRequest and inventory state stored in the agent.

    Args:
        None

    Returns:
        A JSON string representing a GenericResponse object containing:
        - result: True if the stock purchase was successfully executed, False otherwise
        - description: Summary of the purchase decision or failure reason
        - initial_report: Financial report before the transaction (if applicable)
        - new_report: Financial report after the transaction (if applicable)
    """
    quote_request = order_agent.quote_request
    inventory_item_list = order_agent.inventory_item_list.item_list
    inventory_by_name = {item.item_name: item for item in inventory_item_list}

    item_names = quote_request.item_names
    unit_prices = quote_request.unit_prices
    quantities_requested = quote_request.quantities
    quantities_needed = []
    cost_of_order = 0
    for idx, item_name in enumerate(item_names):
        inventory_item = inventory_by_name[item_name]
        quantity_needed = max(
            0,
            quantities_requested[idx] + inventory_item.min_stock_level - inventory_item.current_stock
        )
        quantities_needed.append(quantity_needed)
        cost_of_order += quantity_needed * unit_prices[idx]
    
    request_date = quote_request.request_date
    total_quantity_needed = sum(quantities_needed)
    customer_delivery_date = quote_request.delivery_date
    supplier_delivery_date = date.fromisoformat(get_supplier_delivery_date(str(request_date), total_quantity_needed))
    can_deliver = supplier_delivery_date <= customer_delivery_date

    cash_balance = get_cash_balance(request_date)
    can_afford = cash_balance >= cost_of_order

    generic_response = None
    if can_afford and can_deliver:
        generic_response = perform_order_transaction_helper(item_names, "stock_orders", 
                                                        quantities_needed, unit_prices,
                                                        request_date)
    else:
        description = f"Delivery Date: {supplier_delivery_date} | Request Date: {request_date}\n \
                        Order Cost: {cost_of_order} | Cash Balance: {cash_balance}"
        initial_report = generate_financial_report(request_date)
        generic_response = GenericResponse(result=False, description=description,
                                           initial_report=initial_report, new_report=initial_report)
    CURRENT_SESSION_STATE.order_responses.append(generic_response)
    generic_response_json = generic_response.serialize_to_json()
    return generic_response_json

@tool
def perform_sales_order_for_quote() -> str:
    """
    Executes a sales order based on the current QuoteRequest.

    This function:
    - Uses the requested item names, quantities, and unit prices
    - Records a sales transaction for each item
    - Updates financial records accordingly

    The function operates on the active QuoteRequest stored in the agent's runtime state.

    Args:
        None

    Returns:
        A JSON string representing a GenericResponse object containing:
        - result: True if all sales transactions were successful, False otherwise
        - description: Summary of each transaction (success or failure)
        - initial_report: Financial report before the transactions
        - new_report: Financial report after the transactions
    """
    quote_request = order_agent.quote_request
    generic_response = perform_order_transaction_helper(quote_request.item_names, "sales", 
                                                        quote_request.quantities, quote_request.unit_prices,
                                                        quote_request.request_date)

    CURRENT_SESSION_STATE.order_responses.append(generic_response)
    return generic_response.serialize_to_json()
    

def perform_order_transaction_helper(item_names: List[str], transaction_type: str, 
                                     item_quantities: List[int], item_unit_prices: List[float],
                                     request_date: date) -> GenericResponse:
    initial_report = generate_financial_report(request_date)
    result = True
    description_list = []  
    for i, _ in enumerate(item_names):
        transaction_request =  {"item_name": item_names[i],
                                "transaction_type": transaction_type,
                                "quantity": item_quantities[i],
                                "price": item_quantities[i] * item_unit_prices[i],
                                "date": request_date}
        description = " | ".join([f"{k}: {v}" for k, v in transaction_request.items()])
        try:
            transaction_id = create_transaction(**transaction_request)
            description_list.append(
                f"success: True | transaction_id: {transaction_id} | {description}"
            )
        except Exception as exception:
            description_list.append(
                f"success: False | error: {exception} | {description}"
            )
            result = False
    new_report = generate_financial_report(request_date)
    description = "\n".join(description_list)

    return GenericResponse(initial_report= initial_report, new_report= new_report, result= result, description= description)


# Tool for inventory agent

@tool
def get_inventory_summary() -> str:
    """
    Returns all inventory items as a JSON string.

    Args:
        None

    Returns:
        str: A JSON string representing a list of inventory items.
        Each inventory item contains:
        - item_name
        - unit_price
        - current_stock
        - min_stock_level
    """
    request_date = CURRENT_SESSION_STATE.quote_request.request_date
    inventory = get_inventory_by_column(["item_name", "unit_price", "current_stock", "min_stock_level"], request_date)
    inventory_names = set([inventory[idx]["item_name"] for idx in range(len(inventory))])
    all_possible_inventory_names = set([paper_supplies[idx]["item_name"] for idx in range(len(paper_supplies))])
    not_in_inventory_names = all_possible_inventory_names - inventory_names


    inventory_df = pd.DataFrame(inventory)
    all_possible_inventory_df = pd.DataFrame(paper_supplies)
    all_possible_inventory_df = all_possible_inventory_df.drop(["category"], axis=1)
    all_possible_inventory_df = all_possible_inventory_df.assign(current_stock = 0,min_stock_level = 0)
    not_in_inventory_df = all_possible_inventory_df[
                        ~all_possible_inventory_df['item_name'].isin(inventory_df['item_name'])
                ]
    combined_inventory_df = pd.concat([inventory_df, not_in_inventory_df], ignore_index=True)

    combined_inventory = combined_inventory_df.to_dict(orient="records")

    combined_inventory_item_list = []
    for item in combined_inventory:
        combined_inventory_item_list.append(InventoryItem(**item))
    official_inventory_item_list = InventoryItemList(item_list=combined_inventory_item_list)
    CURRENT_SESSION_STATE.inventory_item_list = official_inventory_item_list
    return official_inventory_item_list.serialize_to_json()

@tool
def evaluate_inventory() -> str:
    """
    Evaluates whether the current QuoteRequest can be fulfilled with available inventory.

    For each requested item, this function:
    - Checks current stock levels as of the request date
    - Compares available stock to the requested quantity
    - Flags any shortages

    The function operates on the active QuoteRequest stored in the agent's runtime state.

    Args:
        None

    Returns:
        A JSON string representing a GenericResponse object containing:
        - result: True if all items can be fulfilled, False otherwise
        - description: A detailed summary of inventory sufficiency for each item
        - initial_report: None
        - new_report: None
    """
    quote_request = inventory_agent.quote_request
    failure = False
    description_list = []
    for idx, item_name in enumerate(quote_request.item_names):
        stock_level_df = get_stock_level(item_name, quote_request.request_date)
        if stock_level_df.empty:
            failure = True
            f"WARNING: Inventory Needed for item: {item_name} - Quantity Requested: {quantity_needed} | Stock Level: 0"
            continue
        stock_level = stock_level_df.current_stock[0]
        quantity_needed = quote_request.quantities[idx]
        if stock_level < quantity_needed:
            failure = True
            description = f"WARNING: Inventory Needed for item: {item_name} - Quantity Requested: {quantity_needed} | Stock Level: {stock_level}"
        else:
            description = f"Inventory sufficient for item: {item_name} - Quantity Requested: {quantity_needed} | Stock Level: {stock_level}"
        description_list.append(description)
    description_of_result = "\n\t*".join(description_list)
    generic_response = GenericResponse(initial_report = None, new_report = None, result = not failure, description = description_of_result)
    CURRENT_SESSION_STATE.inventory_responses.append(generic_response)
    return generic_response.serialize_to_json()

# Tools for quoting agent
@tool
def generate_quote_request_details() -> str:
    """
    Extracts structured quote details from the current quote request.

    Uses the quote description to identify requested items, quantities,
    unit prices, and mood, then returns the completed QuoteRequest as JSON.

    Args:
        None

    Returns:
        A JSON string representation of the completed QuoteRequest.
    """
    quote_request = CURRENT_SESSION_STATE.quote_request
    inventory_item_list = quote_agent.inventory_item_list.item_list
    model = quote_agent.model
    quote_request.mood = helper_generate_mood_quote_request(quote_request, model)
    parsed_quote_request = helper_generate_parsed_quote_request(quote_request,inventory_item_list, model)
    CURRENT_SESSION_STATE.quote_request = parsed_quote_request
    return parsed_quote_request.serialize_to_json()

@tool
def generate_quote_response() -> str:
    """
    Generates a customer-facing quote explanation for the current QuoteRequest.

    This function:
    - Calculates the base quote from item quantities and unit prices
    - Determines an appropriate discount strategy (if any)
    - Computes the final quote amount
    - Generates a natural language explanation of the quote

    The function operates on the active QuoteRequest stored in the agent's runtime state.

    Args:
        None

    Returns:
        A string containing the final quote explanation to be presented to the customer.
    """
    quote_request = quote_agent.quote_request
    model = quote_agent.model
    base_quote = helper_generate_quote_calculation(quote_request)["base_quote"]
    discount_type = helper_generate_discount_for_quote(quote_request, base_quote, model)
    base_quote, final_quote = helper_generate_quote_calculation(quote_request, discount_type).values()
    quote_explanation = helper_generate_quote_explanation(quote_request, base_quote, final_quote, discount_type, model)
    
    quote = Quote(
        request_id = quote_request.id,
        total_amount = final_quote,
        quote_explanation = quote_explanation,
        order_date = quote_request.delivery_date,
        job_type = quote_request.job,
        order_size = quote_request.need_size,
        event_type = quote_request.event
    )

    CURRENT_SESSION_STATE.quote = quote
    return quote_explanation
   
def helper_generate_quote_explanation(quote_request:QuoteRequest, base_quote: float, final_quote: float,
                                      discount_type: str, model) -> str:
    quote_response_examples = ""
    for item_name in quote_request.item_names:
        if item_name is None:
            continue
        quote_history_for_item = search_quote_history(search_terms=[item_name], limit=2)
        for specific_quote_history_for_item in quote_history_for_item:
            quote_response_examples += specific_quote_history_for_item["quote_explanation"]
            quote_response_examples += "\n\n"

    names = quote_request.item_names
    quantities = quote_request.quantities
    prices = quote_request.unit_prices
    item_list_string = ", ".join([f"Item Name: {names[i]} | Item Quantity: {quantities[i]} | Item Prices: {prices[i]}"
                                    for i, _ in enumerate(quote_request.item_names) ])
    discount_type = discount_type if base_quote > final_quote else "none"

    prompt = f"""
        ROLE: You are an expert in developing customer responses for quotes

        TASK:
        You will base your quote response taking the following context into account.

        You MUST ALWAYS Mention these explicilty in your quote response:
        ** Names of items, quantities, and unit prices: {item_list_string}
        ** The original quote amount: {base_quote}

        ONLY IF a discount was applied, you MUST ALWAYS mention these explicitly in your quote response:
        ** The post discount quote amount (ONLY if a discount was applied): {final_quote}
        ** An explanation of how discount works: {helper_get_quote_discount_types()[discount_type]}

        Below are other contextual details that should inform your response:
        ** Mood: {quote_request.mood}
        ** Job: {quote_request.job}
        ** Event Size: {quote_request.need_size}
        ** Quote Request Description: {quote_request.response}
        ** Delivery Date: {quote_request.delivery_date}

        ADDITIONAL RULES:
        ** Do NOT use markdown formatting, including asterisks (*), bold (**), or bullet styling with emphasis.
        ** Use plain text only.
        ** You must mention each required detail exactly once.
        ** Do not repeat the same information in multiple sections.
        ** Don't explicitly mention the discount type name, rather just 
        ** IF there is no discount applied, DO NOT refer to discounts at all

        EXAMPLES:
        Please use the examples below of previous quotes to inform tone and description style.
        Note that the math may be inaccurate in the examples, DO NOT incorporate incorrect logic
        in your response to match that part of their style
        {quote_response_examples}
    """
    
    response = model.generate([{"role": "user", "content": prompt}])
    if hasattr(response, "content"):
        response = response.content

    response = str(response).strip()
    #print(prompt)
    return response

def helper_generate_quote_calculation(quote_request: QuoteRequest, discount_type: Optional[str] = None) -> dict:
    quantities = quote_request.quantities
    unit_prices = quote_request.unit_prices
    base_quote = round(sum(q * p for q, p in zip(quantities, unit_prices)),2)
    quote_response = {"base_quote": base_quote, "final_quote": None}
    if not discount_type:
        return quote_response
    discount_list = list(helper_get_quote_discount_types().keys())
    perc_total = discount_list[0]
    round_total = discount_list[1]
    item_level = discount_list[2]
    no_discount = discount_list[3]

    final_quote_amount = base_quote

    if discount_type == perc_total:
        final_quote_amount = final_quote_amount * 0.9
    elif discount_type == round_total:
        final_quote_amount = (final_quote_amount // 10) * 10
    elif discount_type == item_level:
        item_prices = [q * p for q, p in zip(quantities, unit_prices)]
        max_item_price = max(item_prices)
        final_quote_amount = base_quote - (max_item_price*0.1)
    elif discount_type == no_discount:
        pass
    else:
        raise ValueError(f"ERROR, value {discount_type} is not a valid discount type.")
    quote_response["final_quote"] = round(final_quote_amount,2)
    return quote_response

def helper_generate_parsed_quote_request(quote_request: QuoteRequest, inventory_item_list: List[InventoryItem],
                       model: OpenAIServerModel) -> QuoteRequest:
    raw_quote_request = quote_request.response
    inventory_names_list = [item.item_name for item in inventory_item_list]
    inventory_names_str = ", ".join(inventory_names_list)

    initial_prompt = f"""
            Role: You are an expert at parsing a customer request for quote items and matching them to inventory.

            Constraints:
            ** Return only valid JSON. No explanation.
            ** quantity must always be returned as a number.
            ** original_item_name must contain only the item description.
            ** Do not include quantity, numbers, or unit words in original_item_name.
            ** delivery_date must always be returned in YYYY-MM-DD format.
            ** For each requested item, you must choose exactly one inventory item OR return null if no match exists.
            ** Do not invent inventory items that are not in the inventory list.
            ** If a requested item clearly matches an inventory item, you must return that inventory item name.
            ** Only return null when there is no reasonable inventory match.
            ** Prefer the closest available inventory item, even if it is not an exact match.
            ** When a requested item contains multiple descriptive words, match to the inventory item that overlaps most strongly with the core product type and descriptors.
            ** Keep paper size labels like "A3", "A4", and "A5" in original_item_name if they appear in the customer request.
            ** If a requested item begins with a paper size label before a more specific paper type, do not use the size-based paper as the inventory_item_name.
            ** Instead, choose the paper type itself as the inventory_item_name. Example: "A3 glossy paper" -> original_item_name = "A3 glossy paper", inventory_item_name = "Glossy paper".
            ** If no more specific paper type is present (e.g., "A4 paper"), then use the size-based paper as the inventory_item_name.
            ** Do not return null when a close inventory match exists.
            ** If multiple inventory items are plausible matches, choose the single best match and do not return null due to ambiguity.
            ** If a requested item includes descriptive modifiers before a core paper type, match inventory_item_name to the core paper type when that is the closest available inventory item. Example: "high-quality recycled cardstock" -> inventory_item_name = "Cardstock".
            ** If a requested item includes a size label plus a color descriptor before the generic word "paper", match inventory_item_name to "Colored paper" rather than rejecting it. Example: "A3 colored paper" -> inventory_item_name = "Colored paper".
            ** If a requested item includes descriptive color words before "construction paper", match inventory_item_name to "Construction paper" rather than rejecting it. Example: "colorful construction paper" -> inventory_item_name = "Construction paper".


            Task:
            For each item in the request, extract:
            - original_item_name
            - quantity
            - inventory_item_name

            Also extract the delivery_date.

            Output format:
            {{
                "item_list": [
                    {{
                        "original_item_name": "string",
                        "inventory_item_name": "string or null",
                        "quantity": number
                    }}
                ],
                "delivery_date": "YYYY-MM-DD"
            }}

            Data:
            *********************************
            Below is your inventory list:
            {inventory_names_str}
            *********************************
            Below is your customer request:
            {raw_quote_request}
            *******************************

            Examples:

            Example 1:

            Input:

            inventory list:
            Paper plates, Crepe paper

            customer request:
            I would like to request the following to be delivered by April 10th 2025.

            - 200 sheets of paper plates glossy
            - 100 sheets of crepe paper (different colors)

            Output json:
            {{
                "item_list": [
                    {{
                        "original_item_name": "paper plates glossy",
                        "inventory_item_name": "Paper plates",
                        "quantity": 200
                    }},
                    {{
                        "original_item_name": "crepe paper (different colors)",
                        "inventory_item_name": "Crepe paper",
                        "quantity": 100
                    }}
                ],
                "delivery_date": "2025-04-10"
            }}

            Example 2:

            Input:

            inventory list:
            plates

            customer request:
            I would like to request the following to be delivered by April 10th 2025.

            - 500 sheets of paper plates
            - 1000 sheets of cardboard boxes

            Output json:
            {{
                "item_list": [
                    {{
                        "original_item_name": "paper plates",
                        "inventory_item_name": "plates",
                        "quantity": 500
                    }},
                    {{
                        "original_item_name": "cardboard boxes",
                        "inventory_item_name": null,
                        "quantity": 1000
                    }}
                ],
                "delivery_date": "2025-04-10"
            }}

            Example 3:

            Input:

            inventory list:
            construction paper, Large poster paper (24x36 inches)

            customer request:
            I would like to request the following to be delivered by April 10th 2025.

            - 200 sheets of colorful construction paper
            - 100 sheets of cardboard for signage
            - 100 sheets of A3 colored paper

            Output json:
            {{
                "item_list": [
                    {{
                        "original_item_name": "colorful construction paper",
                        "inventory_item_name": "construction paper",
                        "quantity": 500
                    }},
                    {{
                        "original_item_name": "cardboard for signage",
                        "inventory_item_name": "Large poster paper (24x36 inches)",
                        "quantity": 1000
                    }}
                ],
                "delivery_date": "2025-04-10"
            }}
        """

    class ItemParser(BaseModel):
        original_item_name: str
        inventory_item_name: Optional[str] = None
        quantity: int

    class QuoteRequestParse(BaseModel):
        item_list: List[ItemParser]
        delivery_date: date

    max_attempts = 6
    schema_validation_feedback = ""
    inventory_validation_feedback = ""

    for i in range(max_attempts):
        prompt = initial_prompt

        if schema_validation_feedback:
            prompt += f"""
                                
                    Previous response was invalid JSON or did not match the required schema.
                    Fix the JSON so it matches the required schema exactly.

                    Schema validation error:
                    {schema_validation_feedback}
                    """

        if inventory_validation_feedback:
            prompt += f"""
                                
                    Previous response had an inventory matching issue.
                    The JSON schema was valid, but one or more inventory_item_name values were not in the inventory list.

                    Inventory validation error:
                    {inventory_validation_feedback}
            """

        response = model.generate([
            {"role": "user", "content": prompt}
        ])
        raw_output = response.content

        schema_validation_feedback = ""
        inventory_validation_feedback = ""

        try:
            parsed_output = QuoteRequestParse.model_validate_json(raw_output)
        except ValidationError as e:
            schema_validation_feedback = str(e)
            continue

        invalid_inventory_names = []

        for item in parsed_output.item_list:
            if (
                item.inventory_item_name is not None
                and item.inventory_item_name not in inventory_names_list
            ):
                invalid_inventory_names.append(
                    f'"{item.inventory_item_name}" is not in the inventory list for original item "{item.original_item_name}"'
                )

        if invalid_inventory_names:
            inventory_validation_feedback = "\n".join(invalid_inventory_names)
            continue

        break

    else:
        raise ValueError("Failed to produce valid JSON after max attempts")

    parsed_output_json = parsed_output.model_dump(mode="json")
    quote_request.delivery_date = date.fromisoformat(parsed_output_json["delivery_date"])
    quote_request_df = pd.DataFrame(parsed_output_json['item_list'])[['inventory_item_name', 'quantity']].rename(columns={"inventory_item_name": "item_name"})
    inventory_df = pd.DataFrame([{"item_name": item.item_name, "unit_price": item.unit_price}
                                    for item in inventory_item_list])
    quote_request_df_final = quote_request_df.merge(inventory_df, on="item_name", how="left")
    quote_info_to_fill_request = quote_request_df_final.to_dict(orient='list')
    quote_request.item_names = quote_info_to_fill_request["item_name"]
    quote_request.quantities = quote_info_to_fill_request["quantity"]
    quote_request.unit_prices = quote_info_to_fill_request["unit_price"]    
    return quote_request

def helper_generate_mood_quote_request(quote_request: QuoteRequest, model: OpenAIServerModel) -> str:
    historical_quote_requests = pd.DataFrame(get_historical_quote_requests())

    samples_per_mood_category = 2
    counts = historical_quote_requests["mood"].value_counts()
    possible_moods = counts[counts >= samples_per_mood_category].index.tolist()

    examples = []
    random_seed = 1
    for i, mood in enumerate(historical_quote_requests["mood"].unique()):
        subset = historical_quote_requests[historical_quote_requests["mood"] == mood]
        rows = subset.sample(samples_per_mood_category, random_state=random_seed)
        examples.append(rows)
        
    historical_quote_requests = pd.concat(examples)
    historical_quote_example_string = "\n\n".join(f"Event: {row['event']}\nMood: {row['mood']}" for _, row in historical_quote_requests.iterrows())

    current_quote_raw = quote_request.model_dump(include={'mood','job','need_size','event','response'})
    current_quote_string = f"{current_quote_raw['job']} | {current_quote_raw['need_size']} | {current_quote_raw['event']} | {current_quote_raw['response']}"

    max_retries = 3
    predicted_mood = "neutral"
    for attempt in range(max_retries):
        prompt = f"""
            You are a mood classifier.

            Your task is to classify the current event into exactly one of the following moods: {possible_moods}.
            Return exactly one word from the list. Do not provide explanation.

            Current event:
            {current_quote_string}

            Examples:
            {historical_quote_example_string}
        """
    
        response = model.generate([
                                    {"role": "user", "content": prompt}
                                ])
        if hasattr(response, "content"):
            response = response.content

        response = str(response).strip().lower()

        if response in possible_moods:
            predicted_mood = response
            break
    
    return predicted_mood

def helper_get_quote_discount_types() -> dict:
    discount_types = {
        "percentage": """
            Rule: The total order amount is discounted by 10%.
            Example: 
                Total original order is $100
                Final order is $90
        """ ,
        "rounded_total": """            
        Rule: The total order amount is rounded down to the next ten digit.
            Example 1:
                Total original order is $64
                Final order is $60
            
            Example 2:
                Total original order is $10,006.74
                Final order is $10,000
        """ ,
        "item_level": """
            Rule: A 10% discount was applied to the top priced item.
            Example:
                Total order is $120.
                Total order is now $110.
                Explanation: A4 Paper has a price of $100, $100 * (100%-10%) = $90.
        """,
        "none": """
            Rule: No discount was applied.
            Example:
                Total original order is $105.64
                Final original order is $105.64
            """
    }
    return discount_types

def helper_generate_discount_for_quote(quote_request: QuoteRequest, quote_base_price: float, model: OpenAIServerModel) -> str:
    total_quantity = sum(quote_request.quantities)
    search_results = pd.DataFrame(search_quote_history(search_terms=["discount"], limit=25))
    
    search_results = search_results[search_results["total_amount"] <= quote_base_price]
    if not search_results.empty:
        search_results = search_results.sort_values(by="total_amount", ascending=False).reset_index(drop=True)
        quote_explanation = search_results.iloc[0].quote_explanation

        discount_types = list(helper_get_quote_discount_types().keys())
        prompt = f"""
                    Classify the quote below as exactly one of these four types:

                    - percentage
                    - rounded_total
                    - item_level
                    - none

                    Definitions:
                    - percentage: the quote describes a percent-off discount on the whole order or subtotal
                    - rounded_total: the quote describes lowering or rounding the final total to a cleaner number
                    - item_level: the quote describes lowering the price of one or more specific items or unit prices
                    - none: the quote does not clearly apply a discount

                    If more than one appears, return the main discount type that most directly determines the final price.

                    Return only one of:
                    percentage
                    rounded_total
                    item_level
                    none

                    Quote:
                    {quote_explanation}
        """
        max_attempts = 3
        response = "none"

        for i in range(max_attempts):
            response = model.generate([{"role": "user", "content": prompt}])
            if hasattr(response, "content"):
                response = response.content

            response = str(response).strip().lower()

            if response in discount_types:
                break
            else:
                prompt += f"""

                            Discount Type: {response} is not a valid value in list {discount_types}.
                            Return only one value from the list.
                """

        return response




MODEL = OpenAIServerModel(
    model_id=OPENAI_MODEL,
    api_base=OPENAI_BASE_URL,
    api_key=OPENAI_API_KEY,
)



class Agent(ToolCallingAgent):
    def __init__(self, name: str, system_prompt: str, tools: list, model: OpenAIServerModel):
        # Agent State
        self.quote_request = None
        self.inventory_item_list = None
        
        super().__init__(
            model=model,
            tools=tools,
            name=name,
            description=f"You are the {name}.\n\n{system_prompt}",
            verbosity_level=0
        )

    def run_workflow(self, prompt: str, deserializer: Optional[Callable[[str], Any]] = None):
        """
        full_prompt = prompt
        if deserializer:
            prompt_injection = " ALWAYS return the exact json result of the tool call. ALWAYS Confirm it is valid json."
            full_prompt = prompt + prompt_injection
        """
        result = self.run(prompt)
        # result_json = deserializer(result) if deserializer else result
        #return result_json
        return result


inventory_agent_system_prompt = f"""
    Rules:
    - If asked to get inventory, ONLY call get_inventory_summary.
    - If asked to evaluate inventory, ONLY call evaluate_inventory.
    - After calling the tool, immediately stop.
    - Do not summarize the result.
    - ONLY 1 tool call MAX, NEVER MORE.
    - Do not call final_answer more than once.
    - For the final answer, just return the word "Ok"
"""

quote_agent_system_prompt = f"""
    Rules:
    - If asked to get quote details, ONLY call generate_quote_request_details. DO NOT call generate_quote_response.
    - If asked to get quote response, ONLY call generate_quote_response. DO NOT call generate_quote_request_details.
    - After calling the tool, immediately stop.
    - Do not summarize the result.
    - ONLY 1 tool call MAX, NEVER MORE.
    - Do not call final_answer more than once.
    - For the final answer, just return the word "Ok"
    
"""

order_agent_system_prompt = f"""
    Rules:
    - If asked to perform a stock order, ONLY call perform_stock_purchase_for_quote
    - If asked to perform a sales order ONLY call perform_sales_order_for_quote
    - After calling the tool, immediately stop.
    - Do not summarize the result.
    - ONLY 1 tool call MAX, NEVER MORE.
    - Do not call final_answer more than once.
    - For the final answer, just return the word "Ok"
"""

inventory_agent = Agent(
        name="InventoryWorkerAgent", 
        system_prompt = inventory_agent_system_prompt,
        tools=[get_inventory_summary, evaluate_inventory], 
        model=MODEL)

quote_agent = Agent(
        name="QuoteWorkerAgent", 
        system_prompt = quote_agent_system_prompt,
        tools=[generate_quote_request_details, generate_quote_response],
        model=MODEL)

order_agent =  Agent(
        name="OrderWorkerAgent", 
        system_prompt=order_agent_system_prompt,
        tools=[perform_stock_purchase_for_quote, perform_sales_order_for_quote], 
        model=MODEL)

CURRENT_SESSION_STATE = SingleSessionState()
ALL_SESSIONS = SessionState()




class Orchestrator:
    def __init__(self):
        # Logic behind flag is not implemented for this project,
        # it would allow for persisting quotes / quote_requests
        self.write_quotes = False
    
    async def run_workflow(self, quote_request: QuoteRequest, internal_only_logging: bool=False) -> str:
        
        CURRENT_SESSION_STATE.session_id = quote_request.id
        CURRENT_SESSION_STATE.quote_request = quote_request
        
        print("\tCalling Inventory Agent to get current inventory...")
        inventory_agent.run_workflow("Get inventory.", InventoryItemList.deserialize_from_json)
        inventory_item_list = CURRENT_SESSION_STATE.inventory_item_list
        if internal_only_logging:
            print("\tINTERNAL ONLY! Inventory Retrieved:")
            print(pd.DataFrame([item.model_dump() for item in inventory_item_list.item_list]).to_string(index=False))
            print()
        quote_agent.inventory_item_list = inventory_item_list
        order_agent.inventory_item_list = inventory_item_list
        
        
        print("\tInventory retrieved! Calling quote agent to understand quote from customer request...")
        quote_agent.quote_request = quote_request
        quote_agent.run_workflow("Get quote details. DO NOT EVER get quote response.", QuoteRequest.deserialize_from_json)
        quote_agent.quote_request = CURRENT_SESSION_STATE.quote_request

        quote_request_failure = any(item_name is None for item_name in quote_agent.quote_request.item_names)
        if quote_request_failure:
            ALL_SESSIONS.sessions.append(CURRENT_SESSION_STATE)
            CURRENT_SESSION_STATE.reset()
            return "Order can not be fulfilled: We do not sell the items being requested. Have a nice day!"

        if internal_only_logging:
            print("\tINTERNAL ONLY! Quote Request Retrieved:")
            print(json.dumps(json.loads(quote_agent.quote_request.serialize_to_json()), indent=2))
            print()
        
    
       

        # Perform first inventory review
        print("\tCalling inventory agent to review current inventory for quote request...")
        inventory_reviews = None
        inventory_agent.quote_request = quote_agent.quote_request
        inventory_review_task = asyncio.to_thread(inventory_agent.run_workflow, "Evaluate inventory.", GenericResponse.deserialize_from_json)
        
        await inventory_review_task
        inventory_review = CURRENT_SESSION_STATE.inventory_responses[0]
        

        inventory_reviews = inventory_review
        print("\tInventory Review Finished.")
        if internal_only_logging:
            print("\tINTERNAL ONLY! Below is the finished inventory review:")
            print(json.dumps(json.loads(inventory_review.serialize_to_json()), indent=2))
            print()
        


        # If necessary, conduct an order and second inventory review
        order_response = None
        inventory_review2 = None
        failure = False
        if inventory_review.result == False:
            order_agent.quote_request = quote_agent.quote_request
            print("\tProduct not currently in inventory, calling order agent and inventory agent to see if we can fulfill and place order..")
            await asyncio.to_thread(order_agent.run_workflow, "Perform stock order.", GenericResponse.deserialize_from_json)
            order_response = CURRENT_SESSION_STATE.order_responses[0]
            await asyncio.to_thread(inventory_agent.run_workflow, "Evaluate inventory", GenericResponse.deserialize_from_json)
            inventory_review2 = CURRENT_SESSION_STATE.inventory_responses[1]
            inventory_reviews = (inventory_review, inventory_review2)
            if internal_only_logging:
                print("\tINTERNAL ONLY! Below is the finished order review:")
                print(json.dumps(json.loads(order_response.serialize_to_json()), indent=2))
                print("\tINTERNAL ONLY! Below is the finished second inventry review:")
                print(json.dumps(json.loads(inventory_review2.serialize_to_json()), indent=2))

            inventory_review_failed = not inventory_review2.result
            order_failed = not order_response.result
            failure = inventory_review_failed or order_failed

        failure_string = "Sorry, we could not fulfill your order by the requested delivery date. Have a great day!"
        if not failure:
            print("\tBeginning quote request generation...")
            print()
            quote_task = asyncio.to_thread(quote_agent.run_workflow, "Get quote response.")
            print("\tOrder can be fulfilled. Calling order agent to finalize sale...")
            order_agent.quote_request = quote_agent.quote_request
            sales_transaction_task = asyncio.to_thread(order_agent.run_workflow, "Perform sales order.", GenericResponse.deserialize_from_json)
            await asyncio.gather(quote_task, sales_transaction_task)
            quote = CURRENT_SESSION_STATE.quote
            sales_transaction_response = CURRENT_SESSION_STATE.order_responses[-1]
            if not sales_transaction_response.result:
                failure = True
                if internal_only_logging:
                    print("\tINTERNAL_ONLY! Sales transaction failed...")
                    print(json.dumps(json.loads(sales_transaction_response.serialize_to_json()), indent=2))

                    
        quote_response =  failure_string if failure else quote.quote_explanation
        
        ALL_SESSIONS.sessions.append(CURRENT_SESSION_STATE)
        CURRENT_SESSION_STATE.reset()
        return quote_response



async def run_test_scenarios():
    
    print("Initializing Database...")
    init_database(db_engine)
    try:
        quote_requests_sample = pd.read_csv("quote_requests_sample.csv")
        quote_requests_sample["request_date"] = pd.to_datetime(
            quote_requests_sample["request_date"], format="%m/%d/%y", errors="coerce"
        )
        quote_requests_sample.dropna(subset=["request_date"], inplace=True)
        quote_requests_sample = quote_requests_sample.sort_values("request_date")
    except Exception as e:
        print(f"FATAL: Error loading test data: {e}")
        return

    # Get initial state
    initial_date = quote_requests_sample["request_date"].min().strftime("%Y-%m-%d")
    report = generate_financial_report(initial_date)
    current_cash = report["cash_balance"]
    current_inventory = report["inventory_value"]
    max_initial_quote_id = get_max_quote_id()

    orchestrator = Orchestrator()
    
    results = []
    for idx, row in quote_requests_sample.iterrows():
        print(f"\n=== Request {idx+1} ===")
        print(f"Context: {row['job']} organizing {row['event']}")
        print(f"Request Date: {row['request_date'].date()}")
        print(f"Cash Balance: ${current_cash:.2f}")
        print(f"Inventory Value: ${current_inventory:.2f}")
        
        request_date = row["request_date"].date()
        quote_request = QuoteRequest(
            id = max_initial_quote_id + idx + 1,
            mood = None,
            job = row["job"],
            need_size = row["need_size"],
            event = row["event"],
            response = row["request"],
            request_date = request_date,
            delivery_date = None,
            item_names = None,
            quantities = None,
            unit_prices = None
        )



        print("Thank you for sending us the below quote request. This request is being sent to the manager for processing...\n")
        print(quote_request.response, "\n")
        quote_response = await orchestrator.run_workflow(quote_request=quote_request, internal_only_logging=True)  

        # Update state
        report = generate_financial_report(request_date)
        current_cash = report["cash_balance"]
        current_inventory = report["inventory_value"]

        print(f"Response: {quote_response}")
        print(f"Updated Cash: ${current_cash:.2f}")
        print(f"Updated Inventory: ${current_inventory:.2f}")

        results.append(
            {
                "request_id": idx + 1,
                "request_date": request_date,
                "cash_balance": current_cash,
                "inventory_value": current_inventory,
                "response": quote_response,
            }
        )

        time.sleep(1)

    # Final report
    final_date = quote_requests_sample["request_date"].max().strftime("%Y-%m-%d")
    final_report = generate_financial_report(final_date)
    print("\n===== FINAL FINANCIAL REPORT =====")
    print(f"Final Cash: ${final_report['cash_balance']:.2f}")
    print(f"Final Inventory: ${final_report['inventory_value']:.2f}")

    # Save results
    pd.DataFrame(results).to_csv("test_results.csv", index=False)
    return results


if __name__ == "__main__":
    results = asyncio.run(run_test_scenarios())

log_file.close()
