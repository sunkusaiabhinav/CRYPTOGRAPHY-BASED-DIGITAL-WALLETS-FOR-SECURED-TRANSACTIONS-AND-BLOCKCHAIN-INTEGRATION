from flask import Flask, render_template, request, jsonify
from datetime import datetime, timezone, timedelta
import hashlib
import json
import copy

app = Flask(__name__)

# Timezone for IST
IST = timezone(timedelta(hours=5, minutes=30))

# Blockchain class
class Blockchain:
    def __init__(self):
        self.chain = []
        self.pending_transactions = []
        self.create_genesis_block()

    def create_genesis_block(self):
        """Creates the first block of the blockchain."""
        genesis_block = {
            "index": 1,
            "timestamp": datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S %Z"),
            "transactions": [],
            "previous_hash": "0",
            "nonce": 0,
        }
        genesis_block["hash"] = self.calculate_block_hash(genesis_block)
        self.chain.append(genesis_block)

    def calculate_block_hash(self, block):
        """Calculate the hash of a block."""
        # Create a copy of the block without the hash
        block_to_hash = block.copy()
        block_to_hash.pop('hash', None)
        
        # Sort the dictionary to ensure consistent hashing
        block_string = json.dumps(block_to_hash, sort_keys=True)
        return hashlib.sha256((block_string + str(block_to_hash.get('nonce', 0))).encode()).hexdigest()

    def create_block(self, previous_hash):
        """Creates a new block and resets pending transactions."""
        block = {
            "index": len(self.chain) + 1,
            "timestamp": datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S %Z"),
            "transactions": self.pending_transactions.copy(),
            "previous_hash": previous_hash,
            "nonce": 0,
        }
        block["hash"] = self.mine_block(block)
        self.pending_transactions = []
        return block

    def mine_block(self, block):
        """Performs proof of work to find a valid hash."""
        difficulty = 3  # Adjust difficulty here
        while True:
            block["nonce"] += 1
            block_hash = self.calculate_block_hash(block)
            if block_hash[:difficulty] == "0" * difficulty:
                return block_hash

    def add_transaction(self, sender, receiver, amount):
        """Adds a transaction to the list of pending transactions."""
        transaction = {
            "id": len(self.pending_transactions),
            "sender": sender,
            "receiver": receiver,
            "amount": float(amount),
            "timestamp": datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S %Z"),
        }
        self.pending_transactions.append(transaction)
        return transaction

    def validate_chain(self):
        """Checks the integrity of the entire blockchain."""
        for i in range(1, len(self.chain)):
            current = self.chain[i]
            previous = self.chain[i - 1]

            # Check hash validity
            if current["previous_hash"] != previous["hash"]:
                return False, f"Block {i}: Invalid previous hash"
            
            # Verify block hash
            calculated_hash = self.calculate_block_hash(current)
            if calculated_hash != current["hash"]:
                return False, f"Block {i}: Invalid block hash"
            
            # Check proof of work
            if not current["hash"].startswith("0" * 3):
                return False, f"Block {i}: Invalid proof of work"
        
        return True, "Blockchain is valid"

    def get_transaction_by_id(self, transaction_id):
        """Retrieves a transaction by its ID."""
        # Search in pending transactions
        for transaction in self.pending_transactions:
            if transaction['id'] == transaction_id:
                return transaction
        
        # Search in mined blocks
        for block in self.chain:
            for transaction in block['transactions']:
                if transaction['id'] == transaction_id:
                    return transaction
        
        return None

    def get_block_transactions(self, block_index):
        """Retrieves transactions for a specific block."""
        if 0 < block_index <= len(self.chain):
            return self.chain[block_index - 1]['transactions']
        return None

# Initialize the blockchain
blockchain = Blockchain()

@app.route('/')
def dashboard():
    """Render the dashboard with dynamic content blocks."""
    pending_transactions_html = ''.join([
        f'''
        <div class="bg-blue-50 p-3 rounded-lg flex justify-between items-center">
            <div>
                <p class="font-semibold">Sender: {tx['sender']}</p>
                <p class="text-gray-600">Receiver: {tx['receiver']}</p>
                <p class="text-green-600">Amount: {tx['amount']}</p>
                <small class="text-gray-500">{tx['timestamp']}</small>
            </div>
            <button class="transaction-details-btn bg-blue-500 text-white px-2 py-1 rounded" 
                    data-index="{tx['id']}">
                View Details
            </button>
        </div>
        ''' for tx in blockchain.pending_transactions
    ])

    blocks_html = ''.join([
        f'''
        <div class="bg-purple-50 p-3 rounded-lg flex justify-between items-center">
            <div>
                <p class="font-bold text-purple-700">Block #{block['index']}</p>
                <p class="break-words">Hash: {block['hash']}</p>
                <p>Timestamp: {block['timestamp']}</p>
                <p>Transactions: {len(block['transactions'])}</p>
            </div>
            <button class="block-transactions-btn bg-purple-500 text-white px-2 py-1 rounded" 
                    data-block-index="{block['index']}">
                View Transactions
            </button>
        </div>
        ''' for block in blockchain.chain
    ])

    return render_template('dashboard.html', 
                           pending_transactions_html=pending_transactions_html,
                           blocks_html=blocks_html)

@app.route('/send', methods=['POST'])
def send():
    """Handles sending money (creating a transaction)."""
    data = request.json
    sender = data.get("sender")
    receiver = data.get("receiver")
    amount = data.get("amount")
    if not sender or not receiver or not amount:
        return jsonify({"message": "Invalid transaction data"}), 400

    transaction = blockchain.add_transaction(sender, receiver, amount)
    return jsonify({"message": "Transaction added", "transaction": transaction}), 200

@app.route('/transaction/<int:transaction_id>', methods=['GET'])
def get_transaction(transaction_id):
    """Retrieves transaction details."""
    transaction = blockchain.get_transaction_by_id(transaction_id)
    if transaction:
        return jsonify(transaction), 200
    return jsonify({"message": "Transaction not found"}), 404

@app.route('/block/<int:block_index>/transactions', methods=['GET'])
def get_block_transactions(block_index):
    """Retrieves transactions for a specific block."""
    transactions = blockchain.get_block_transactions(block_index)
    if transactions is not None:
        return jsonify(transactions), 200
    return jsonify({"message": "Block not found"}), 404

@app.route('/mine', methods=['GET'])
def mine():
    """Mines a new block and adds it to the blockchain."""
    if not blockchain.pending_transactions:
        return jsonify({"message": "No transactions to mine"}), 400

    previous_hash = blockchain.chain[-1]["hash"]
    new_block = blockchain.create_block(previous_hash)
    blockchain.chain.append(new_block)
    return jsonify({"message": f"Block #{new_block['index']} mined", "block": new_block}), 200

@app.route('/validate', methods=['GET'])
def validate():
    """Validates the entire blockchain."""
    is_valid, message = blockchain.validate_chain()
    return jsonify({"message": message, "valid": is_valid}), 200

if __name__ == '__main__':
    app.run(debug=True)