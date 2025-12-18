from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import List, Optional, Dict, Any
import random
import uuid
from datetime import datetime, timedelta
import json
import os
import hashlib
import jwt
from passlib.context import CryptContext
import secrets

# Import blockchain from your original code
import datetime as _dt
import hashlib as _hashlib
import json as _json

class Blockchain:
    def __init__(self) -> None:
        self.chain = list()
        genesis_block = self._create_block(data="Genesis Block - Energy Trading Platform", proof=69, previous_hash="0000", index=0)
        self.chain.append(genesis_block)

    def mine_block(self, data: str) -> dict:
        previous_block = self.get_previous_block()
        previous_proof = previous_block["proof"]
        index = len(self.chain) + 1
        proof = self._proof_of_work(previous_proof, index, data)
        previous_hash = self._hash(block=previous_block)
        block = self._create_block(data=data, proof=proof, previous_hash=previous_hash, index=index)
        self.chain.append(block)
        return block

    def _hash(self, block: dict) -> str:
        # Ensure that the block content is consistently ordered for hashing
        # by sorting keys, and handling potential datetime objects if not stringified
        block_copy = block.copy()
        # Ensure timestamp is a string for consistent hashing
        block_copy["timestamp"] = str(block_copy["timestamp"])
        encoded_block = _json.dumps(block_copy, sort_keys=True).encode()
        return _hashlib.sha256(encoded_block).hexdigest()

    def _to_digest(self, new_proof: int, previous_proof: int, index: int, data: str) -> bytes:
        to_digest = str(new_proof**3 - previous_proof**2 + index) + data
        return to_digest.encode()

    def _proof_of_work(self, previous_proof: int, index: int, data: str) -> int:
        new_proof = 1
        check_proof = False
        while not check_proof:
            to_digest = self._to_digest(new_proof, previous_proof, index, data)
            hash_value = _hashlib.sha256(to_digest).hexdigest()
            if hash_value[:4] == "0000": # Difficulty target: hash must start with "0000"
                check_proof = True
            else:
                new_proof += 1
        return new_proof

    def get_previous_block(self) -> dict:
        return self.chain[-1]

    def _create_block(self, data: str, proof: int, previous_hash: str, index: int) -> dict:
        block = {
            "index": index,
            "timestamp": str(_dt.datetime.now()), # Store timestamp as string
            "data": data,
            "proof": proof,
            "previous_hash": previous_hash,
        }
        return block

    def is_chain_valid(self) -> bool:
        current_block = self.chain[0]
        block_index = 1
        while block_index < len(self.chain):
            next_block = self.chain[block_index]
            if next_block["previous_hash"] != self._hash(current_block):
                return False

            # Re-calculate proof of work to verify
            next_index, next_data, next_proof = (
                next_block["index"],
                next_block["data"],
                next_block["proof"],
            )
            # Need previous proof from the current_block being validated against
            current_proof = current_block["proof"]
            hash_value = _hashlib.sha256(
                self._to_digest(
                    new_proof=next_proof,
                    previous_proof=current_proof,
                    index=next_index,
                    data=next_data,
                )
            ).hexdigest()
            if hash_value[:4] != "0000":
                return False

            current_block = next_block
            block_index += 1
        return True


app = FastAPI(title="Energy Trading Platform with Blockchain")

# Security setup
# Generate a new secret key for each run or load from environment variables for production
SECRET_KEY = secrets.token_urlsafe(32)
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer()

# Initialize blockchain
blockchain = Blockchain()

# Simple data models
def create_user(wallet_id: str, name: str, user_type: str, wallet_balance: float, energy_balance: float, username: str = None, password: str = None) -> Dict[str, Any]:
    return {
        "wallet_id": wallet_id,
        "name": name,
        "type": user_type,
        "wallet_balance": wallet_balance,
        "energy_balance": energy_balance,
        "username": username or f"user_{wallet_id[-6:].lower()}",
        "hashed_password": pwd_context.hash(password or "password123"),
        "created_at": datetime.now().isoformat(),
        "is_active": True
    }

def create_order(order_id: str, user_wallet_id: str, order_type: str, quantity: float, price: float, status: str = "pending") -> Dict[str, Any]:
    return {
        "order_id": order_id,
        "user_wallet_id": user_wallet_id,
        "order_type": order_type,
        "quantity": quantity,
        "price": price,
        "timestamp": datetime.now().isoformat(),
        "status": status
    }

def create_trade(trade_id: str, buyer_wallet_id: str, seller_wallet_id: str, quantity: float, price: float) -> Dict[str, Any]:
    return {
        "trade_id": trade_id,
        "buyer_wallet_id": buyer_wallet_id,
        "seller_wallet_id": seller_wallet_id,
        "quantity": quantity,
        "price": price,
        "timestamp": datetime.now().isoformat(),
        "total_value": quantity * price
    }

# In-memory storage
users = []
orders = []
trades = []
market_data = {
    "current_price": 5.50,
    "price_history": [],
    "volume_24h": 0,
    "total_trades": 0,
    "blockchain_height": 1
}

# Authentication functions
def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Could not validate credentials"
            )
        return username
    except jwt.PyJWTError as e:
        print(f"JWT Error: {e}") # Log the error for debugging
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials"
        )

def get_current_user(username: str = Depends(verify_token)):
    user = next((u for u in users if u["username"] == username), None)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found"
        )
    return user

# Generate sample users with authentication
def generate_users():
    user_types = ["consumer", "producer", "prosumer"]
    names = [
        "Rajesh Kumar", "Priya Sharma", "Amit Singh", "Sunita Patel", "Vikram Joshi",
        "Anita Gupta", "Ravi Mehta", "Kavya Reddy", "Suresh Nair", "Deepika Rao",
        "Manoj Agarwal", "Sita Iyer", "Rahul Saxena", "Meera Jain", "Arun Pillai",
        "Neha Kapoor", "Sanjay Tiwari", "Pooja Malhotra", "Kiran Desai", "Arjun Shah",
        "Lakshmi Menon", "Rohit Bhat", "Shreya Ghosh", "Nitin Kulkarni", "Divya Sinha",
        "Harish Pandey", "Rekha Bansal", "Ajay Verma", "Manju Devi", "Sandeep Kumar",
        "Preeti Aggarwal", "Naveen Chand", "Swati Bhardwaj", "Yogesh Thakur", "Asha Rani",
        "Vishal Gupta", "Ritu Singh", "Prakash Jha", "Seema Chopra", "Gaurav Mishra",
        "Nisha Goel", "Ramesh Yadav", "Kavita Arora", "Subhash Modi", "Usha Devi",
        "Alok Dubey", "Sushma Rani", "Pankaj Sood", "Shilpa Bakshi", "Vinod Kumar"
    ]

    for i, name in enumerate(names):
        wallet_id = f"0x{uuid.uuid4().hex[:12].upper()}"
        user = create_user(
            wallet_id=wallet_id,
            name=name,
            user_type=random.choice(user_types),
            wallet_balance=random.uniform(10000, 100000),
            energy_balance=random.uniform(0, 1000) if random.choice([True, False]) else 0,
            username=f"user_{i+1:03d}",
            password="password123" # All sample users have "password123"
        )
        users.append(user)

# Initialize with sample data
generate_users()

# Generate some initial market data
for i in range(24):
    market_data["price_history"].append({
        "time": f"{i:02d}:00", # Fixed the time format for better chart labels
        "price": random.uniform(4.0, 7.0)
    })

@app.on_event("startup")
async def startup_event():
    os.makedirs("static", exist_ok=True)
    os.makedirs("templates", exist_ok=True)
    # Create a dummy index.html if it doesn't exist
    if not os.path.exists("templates/index.html"):
        with open("templates/index.html", "w") as f:
            f.write("<!-- Frontend content will be injected here by the assistant -->")
    app.mount("/static", StaticFiles(directory="static"), name="static")

    print("🔋 Enhanced Energy Trading Platform Started!")
    print(f"📊 Generated {len(users)} users with authentication. Default password for all: 'password123'")
    print(f"⛓️ Blockchain initialized with {len(blockchain.chain)} blocks")
    print("🌐 Server running at http://localhost:8000")

@app.get("/", response_class=HTMLResponse)
async def get_dashboard():
    try:
        with open("templates/index.html", "r") as f:
            return HTMLResponse(content=f.read())
    except FileNotFoundError:
        return HTMLResponse(content="""
        <!DOCTYPE html>
        <html><head><title>Energy Trading Platform</title></head>
        <body style="font-family: Arial; padding: 20px; background: linear-gradient(135deg, #ff7b00, #ff9500);">
        <h1>🔋 Energy Trading Platform</h1>
        <p>Please ensure templates/index.html exists with the frontend code.</p>
        <p>📚 Visit <a href="/docs" style="color: white;">/docs</a> for API documentation.</p>
        <p>🔐 Default login: username: user_001, password: password123</p>
        </body></html>""")

# Authentication endpoints
@app.post("/api/auth/login")
async def login(login_data: Dict[str, str]):
    username = login_data.get("username")
    password = login_data.get("password")

    user = next((u for u in users if u["username"] == username), None)
    if not user or not verify_password(password, user["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password"
        )

    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user["username"]}, expires_delta=access_token_expires
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": {
            "wallet_id": user["wallet_id"],
            "name": user["name"],
            "username": user["username"],
            "type": user["type"],
            "wallet_balance": round(user["wallet_balance"], 2), # Round for display
            "energy_balance": round(user["energy_balance"], 2) # Round for display
        }
    }

@app.post("/api/auth/register")
async def register_user(user_data: Dict[str, str]):
    name = user_data.get("name")
    user_type = user_data.get("type")
    username = user_data.get("username")
    password = user_data.get("password")

    if not all([name, user_type, username, password]):
        raise HTTPException(status_code=400, detail="All fields are required for registration.")

    if next((u for u in users if u["username"] == username), None):
        raise HTTPException(status_code=400, detail="Username already registered.")

    wallet_id = f"0x{uuid.uuid4().hex[:12].upper()}"
    new_user = create_user(
        wallet_id=wallet_id,
        name=name,
        user_type=user_type,
        wallet_balance=random.uniform(5000, 15000), # Starting balance for new users
        energy_balance=random.uniform(0, 200), # Starting energy for new users
        username=username,
        password=password
    )
    users.append(new_user)

    # Log registration on blockchain
    registration_data = json.dumps({
        "type": "user_registered",
        "username": new_user["username"],
        "wallet_id": new_user["wallet_id"],
        "user_type": new_user["type"]
    })
    blockchain.mine_block(registration_data)
    market_data["blockchain_height"] = len(blockchain.chain)


    return {"message": "User registered successfully", "wallet_id": new_user["wallet_id"]}


@app.get("/api/auth/me")
async def get_current_user_info(current_user: dict = Depends(get_current_user)):
    return {
        "wallet_id": current_user["wallet_id"],
        "name": current_user["name"],
        "username": current_user["username"],
        "type": current_user["type"],
        "wallet_balance": round(current_user["wallet_balance"], 2),
        "energy_balance": round(current_user["energy_balance"], 2)
    }

# Existing endpoints with authentication
@app.get("/api/users")
async def get_users(current_user: dict = Depends(get_current_user)):
    # Return users without sensitive data
    safe_users = []
    for user in users:
        safe_users.append({
            "wallet_id": user["wallet_id"],
            "name": user["name"],
            "type": user["type"],
            "wallet_balance": round(user["wallet_balance"], 2),
            "energy_balance": round(user["energy_balance"], 2),
            "username": user["username"]
        })
    return {"users": safe_users}

@app.get("/api/users/{wallet_id}")
async def get_user(wallet_id: str, current_user: dict = Depends(get_current_user)):
    user = next((u for u in users if u["wallet_id"] == wallet_id), None)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    return {
        "user": {
            "wallet_id": user["wallet_id"],
            "name": user["name"],
            "type": user["type"],
            "wallet_balance": round(user["wallet_balance"], 2),
            "energy_balance": round(user["energy_balance"], 2),
            "username": user["username"]
        }
    }

@app.get("/api/orders")
async def get_orders(current_user: dict = Depends(get_current_user)):
    # In a real app, you might filter orders by the current_user's wallet_id
    # For simplicity here, we return all orders, but the frontend filters for display.
    return {"orders": orders}

@app.post("/api/orders")
async def place_order(order_data: Dict[str, Any], current_user: dict = Depends(get_current_user)):
    # The frontend is implicitly sending the logged-in user's wallet_id.
    # We validate that the order is placed by the logged-in user.
    if current_user["wallet_id"] != order_data["user_wallet_id"]:
         raise HTTPException(status_code=403, detail="Unauthorized: Order must be placed by the logged-in user.")

    user = current_user # Use the authenticated current_user object

    # Validate order
    if order_data["order_type"] == "sell" and user["energy_balance"] < order_data["quantity"]:
        raise HTTPException(status_code=400, detail="Insufficient energy balance")

    if order_data["order_type"] == "buy":
        required_amount = order_data["quantity"] * order_data["price"]
        if user["wallet_balance"] < required_amount:
            raise HTTPException(status_code=400, detail="Insufficient wallet balance")

    order = create_order(
        order_id=f"ORD-{uuid.uuid4().hex[:8].upper()}",
        user_wallet_id=order_data["user_wallet_id"],
        order_type=order_data["order_type"],
        quantity=order_data["quantity"],
        price=order_data["price"]
    )

    orders.append(order)

    # Record order on blockchain
    order_data_str = json.dumps({
        "type": "order_placed",
        "order_id": order["order_id"],
        "user": user["username"],
        "order_type": order["order_type"],
        "quantity": order["quantity"],
        "price": order["price"]
    })

    blockchain.mine_block(order_data_str)
    market_data["blockchain_height"] = len(blockchain.chain)

    # Try to match orders
    match_orders()

    return {"message": "Order placed successfully", "order_id": order["order_id"]}

def match_orders():
    """Enhanced double auction matching with blockchain recording"""
    buy_orders = [o for o in orders if o["order_type"] == "buy" and o["status"] == "pending"]
    sell_orders = [o for o in orders if o["order_type"] == "sell" and o["status"] == "pending"]

    buy_orders.sort(key=lambda x: x["price"], reverse=True)
    sell_orders.sort(key=lambda x: x["price"])

    for buy_order in buy_orders:
        for sell_order in sell_orders:
            if buy_order["price"] >= sell_order["price"] and buy_order["status"] == "pending" and sell_order["status"] == "pending":
                trade_quantity = min(buy_order["quantity"], sell_order["quantity"])
                trade_price = (buy_order["price"] + sell_order["price"]) / 2

                trade = create_trade(
                    trade_id=f"TRD-{uuid.uuid4().hex[:8].upper()}",
                    buyer_wallet_id=buy_order["user_wallet_id"],
                    seller_wallet_id=sell_order["user_wallet_id"],
                    quantity=trade_quantity,
                    price=trade_price
                )
                trades.append(trade)

                # Update user balances
                buyer = next(u for u in users if u["wallet_id"] == buy_order["user_wallet_id"])
                seller = next(u for u in users if u["wallet_id"] == sell_order["user_wallet_id"])

                total_cost = trade_quantity * trade_price
                buyer["wallet_balance"] -= total_cost
                buyer["energy_balance"] += trade_quantity
                seller["wallet_balance"] += total_cost
                seller["energy_balance"] -= trade_quantity

                # Update order quantities
                buy_order["quantity"] -= trade_quantity
                sell_order["quantity"] -= trade_quantity

                if buy_order["quantity"] == 0:
                    buy_order["status"] = "completed"
                if sell_order["quantity"] == 0:
                    sell_order["status"] = "completed"

                # Record trade on blockchain
                trade_data = json.dumps({
                    "type": "trade_executed",
                    "trade_id": trade["trade_id"],
                    "buyer": buyer["username"],
                    "seller": seller["username"],
                    "quantity": trade_quantity,
                    "price": trade_price,
                    "total_value": total_cost
                })

                blockchain.mine_block(trade_data)

                # Update market data
                market_data["current_price"] = trade_price
                market_data["volume_24h"] += trade_quantity
                market_data["total_trades"] += 1
                market_data["blockchain_height"] = len(blockchain.chain)

                break

@app.get("/api/trades")
async def get_trades(current_user: dict = Depends(get_current_user)):
    return {"trades": trades}

@app.get("/api/market-data")
async def get_market_data(current_user: dict = Depends(get_current_user)):
    return market_data

@app.get("/api/blockchain")
async def get_blockchain(current_user: dict = Depends(get_current_user)):
    return {
        "chain": blockchain.chain,
        "length": len(blockchain.chain),
        "is_valid": blockchain.is_chain_valid()
    }

@app.get("/api/blockchain/latest")
async def get_latest_blocks(current_user: dict = Depends(get_current_user)):
    # Return the last 10 blocks for display
    return {
        "latest_blocks": blockchain.chain[-10:],
        "chain_height": len(blockchain.chain)
    }

@app.delete("/api/orders/{order_id}")
async def cancel_order(order_id: str, current_user: dict = Depends(get_current_user)):
    order = next((o for o in orders if o["order_id"] == order_id), None)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    # Check if user owns the order
    if order["user_wallet_id"] != current_user["wallet_id"]:
        raise HTTPException(status_code=403, detail="Not authorized to cancel this order")

    if order["status"] != "pending":
        raise HTTPException(status_code=400, detail="Cannot cancel non-pending order")

    order["status"] = "cancelled"

    # Record cancellation on blockchain
    cancel_data = json.dumps({
        "type": "order_cancelled",
        "order_id": order_id,
        "user": current_user["username"]
    })

    blockchain.mine_block(cancel_data)
    market_data["blockchain_height"] = len(blockchain.chain)

    return {"message": "Order cancelled successfully"}

if __name__ == "__main__":
    import uvicorn
    # Important: Set reload=True for development to automatically restart on code changes
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True, app_dir=".") # Added app_dir for correct path resolution
