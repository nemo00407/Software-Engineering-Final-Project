import os
import json
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

# Configuration
app = Flask(__name__)
app.config['SECRET_KEY'] = 'dev-secret-key-change-in-production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///food_ordering.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# --- Models ---
class User(db.Model):
    __tablename__ = 'user'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(120), nullable=False)
    type = db.Column(db.String(20))

    __mapper_args__ = {
        'polymorphic_identity': 'user',
        'polymorphic_on': type
    }

class Customer(User):
    __tablename__ = 'customer'
    id = db.Column(db.Integer, db.ForeignKey('user.id'), primary_key=True)
    orders = db.relationship('Order', backref='customer', lazy=True)

    __mapper_args__ = {
        'polymorphic_identity': 'customer',
    }

class Merchant(User):
    __tablename__ = 'merchant'
    id = db.Column(db.Integer, db.ForeignKey('user.id'), primary_key=True)
    store = db.relationship('Store', backref='merchant', uselist=False, lazy=True)

    __mapper_args__ = {
        'polymorphic_identity': 'merchant',
    }

class Store(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    merchant_id = db.Column(db.Integer, db.ForeignKey('merchant.id'), nullable=False)
    products = db.relationship('Product', backref='store', lazy=True, cascade="all, delete-orphan")

class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    price = db.Column(db.Integer, nullable=False)
    store_id = db.Column(db.Integer, db.ForeignKey('store.id'), nullable=False)

class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('customer.id'), nullable=False)
    store_id = db.Column(db.Integer, db.ForeignKey('store.id'), nullable=False)
    store = db.relationship('Store', backref=db.backref('orders', lazy=True))
    items = db.Column(db.Text, nullable=False) # JSON string
    total = db.Column(db.Integer, nullable=False)
    address = db.Column(db.String(200), nullable=False)
    payment = db.Column(db.String(50), nullable=False)
    status = db.Column(db.String(20), default='Received') # Received, Preparing, Ready, Picked Up
    time = db.Column(db.String(50), default=datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

# --- Helpers ---
def init_db():
    with app.app_context():
        db.create_all()
        print("Database initialized.")

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in first.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def merchant_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session or session.get('role') != 'merchant':
            flash('Merchant access required.', 'danger')
            return redirect(url_for('homepage'))
        return f(*args, **kwargs)
    return decorated_function

# --- Routes ---

@app.route('/')
def index():
    if 'user_id' in session and session.get('role') == 'merchant':
        return redirect(url_for('merchant_dashboard'))
    return redirect(url_for('homepage'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        role = request.form.get('role') # 'customer' or 'merchant'
        
        if User.query.filter_by(username=username).first():
            flash('Username already exists.', 'danger')
            return redirect(url_for('register'))
        
        if role == 'merchant':
            new_user = Merchant(username=username, password_hash=generate_password_hash(password))
        else:
            new_user = Customer(username=username, password_hash=generate_password_hash(password))
            
        db.session.add(new_user)
        db.session.commit()
        flash('Registration successful! Please log in.', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password_hash, password):
            session['user_id'] = user.id
            session['username'] = user.username
            session['role'] = user.type # 'customer' or 'merchant'
            
            # Initialize cart for customers
            if user.type == 'customer' and 'cart' not in session:
                session['cart'] = {'items': [], 'total': 0}
            
            flash('Logged in successfully.', 'success')
            if user.type == 'merchant':
                return redirect(url_for('merchant_dashboard'))
            return redirect(url_for('homepage'))
        
        flash('Invalid username or password.', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully.', 'info')
    return redirect(url_for('login'))

@app.route('/homepage')
def homepage():
    stores = Store.query.all()
    return render_template('homepage.html', stores=stores)

@app.route('/store/<int:store_id>')
def store_products(store_id):
    store = Store.query.get_or_404(store_id)
    return render_template('store.html', store=store)

@app.route('/search')
def search():
    query = request.args.get('q', '')
    if query:
        search_stores = Store.query.filter(Store.name.ilike(f'%{query}%')).all()
    else:
        search_stores = []
    return render_template('homepage.html', stores=search_stores, search_query=query)

# --- Cart Implementation ---
@app.route('/add_to_cart/<int:product_id>', methods=['POST'])
@login_required
def add_to_cart(product_id):
    if session.get('role') != 'customer':
         flash('Only customers can shop.', 'warning')
         return redirect(url_for('index'))

    product = Product.query.get_or_404(product_id)
    cart = session.get('cart', {'items': [], 'total': 0})
    
    # Check if item exists
    found = False
    for item in cart['items']:
        if item['id'] == product.id:
            item['qty'] += 1
            found = True
            break
    
    if not found:
        cart['items'].append({
            'id': product.id,
            'name': product.name,
            'price': product.price,
            'qty': 1,
            'store_id': product.store_id,
            'store_name': product.store.name
        })
    
    # Update total
    cart['total'] += product.price
    session['cart'] = cart
    flash(f'Added {product.name} to cart.', 'success')
    return redirect(request.referrer or url_for('homepage'))

@app.route('/cart')
@login_required
def view_cart():
    cart = session.get('cart', {'items': [], 'total': 0})
    return render_template('cart.html', cart=cart)

@app.route('/update_cart/<int:product_id>', methods=['POST'])
@login_required
def update_cart(product_id):
    action = request.form.get('action')
    cart = session.get('cart', {'items': [], 'total': 0})
    
    for item in cart['items']:
        if item['id'] == product_id:
            if action == 'increase':
                item['qty'] += 1
                cart['total'] += item['price']
            elif action == 'decrease':
                item['qty'] -= 1
                cart['total'] -= item['price']
                if item['qty'] <= 0:
                    cart['items'].remove(item)
            break
            
    session['cart'] = cart
    return redirect(url_for('view_cart'))

@app.route('/remove_item/<int:product_id>', methods=['POST'])
@login_required
def remove_item(product_id):
    cart = session.get('cart', {'items': [], 'total': 0})
    for item in cart['items']:
        if item['id'] == product_id:
            cart['total'] -= (item['price'] * item['qty'])
            cart['items'].remove(item)
            break
    session['cart'] = cart
    flash('Item removed.', 'info')
    return redirect(url_for('view_cart'))

@app.route('/checkout', methods=['GET', 'POST'])
@login_required
def checkout():
    cart = session.get('cart', {'items': [], 'total': 0})
    if not cart['items']:
        flash('Your cart is empty.', 'warning')
        return redirect(url_for('homepage'))

    if request.method == 'POST':
        address = request.form.get('address')
        payment = request.form.get('payment')
        
        # Group items by store_id
        orders_by_store = {}
        for item in cart['items']:
            store_id = item['store_id']
            if store_id not in orders_by_store:
                orders_by_store[store_id] = {'items': [], 'total': 0}
            orders_by_store[store_id]['items'].append(item)
            orders_by_store[store_id]['total'] += (item['price'] * item['qty'])
        
        # Create Order for each store
        for store_id, data in orders_by_store.items():
            new_order = Order(
                user_id=session['user_id'],
                store_id=store_id,
                items=json.dumps(data['items']),
                total=data['total'],
                address=address,
                payment=payment
            )
            db.session.add(new_order)
            
        db.session.commit()
        
        session['cart'] = {'items': [], 'total': 0}
        flash('Orders placed successfully!', 'success')
        return redirect(url_for('orders'))
        
    return render_template('checkout.html', cart=cart)

@app.route('/orders')
@login_required
def orders():
    if session.get('role') == 'merchant':
        return redirect(url_for('merchant_dashboard'))
        
    user_orders = Order.query.filter_by(user_id=session['user_id']).order_by(Order.id.desc()).all()
    orders_data = []
    for order in user_orders:
        store = Store.query.get(order.store_id)
        orders_data.append({
            'id': order.id,
            'time': order.time,
            'total': order.total,
            'address': order.address,
            'payment': order.payment,
            'status': order.status,
            'store_name': store.name if store else 'Unknown Store',
            'items': json.loads(order.items)
        })
    return render_template('orders.html', orders=orders_data)

# --- Merchant Routes ---

@app.route('/merchant_dashboard')
@merchant_required
def merchant_dashboard():
    merchant = Merchant.query.get(session['user_id'])
    store = merchant.store
    
    if not store:
        return render_template('merchant_dashboard.html', store=None)
    
    # Get incoming orders
    incoming_orders = Order.query.filter_by(store_id=store.id).order_by(Order.id.desc()).all()
    # Process orders for template
    orders_list = []
    for o in incoming_orders:
        orders_list.append({
            'id': o.id,
            'items': json.loads(o.items),
            'total': o.total,
            'status': o.status,
            'customer': o.customer.username,
            'address': o.address,
            'time': o.time
        })

    return render_template('merchant_dashboard.html', store=store, orders=orders_list)

@app.route('/create_store', methods=['POST'])
@merchant_required
def create_store():
    name = request.form.get('name')
    if Store.query.filter_by(name=name).first():
        flash('Store name already exists.', 'warning')
    else:
        new_store = Store(name=name, merchant_id=session['user_id'])
        db.session.add(new_store)
        db.session.commit()
        flash('Store created successfully.', 'success')
    return redirect(url_for('merchant_dashboard'))

@app.route('/add_product', methods=['POST'])
@merchant_required
def add_product():
    merchant = Merchant.query.get(session['user_id'])
    store = merchant.store
    if not store:
        flash('You must create a store first.', 'danger')
        return redirect(url_for('merchant_dashboard'))

    name = request.form.get('name')
    price = request.form.get('price')
    
    try:
        price = int(price)
        new_product = Product(name=name, price=price, store_id=store.id)
        db.session.add(new_product)
        db.session.commit()
        flash('Product added successfully.', 'success')
    except ValueError:
        flash('Invalid price.', 'danger')
        
    return redirect(url_for('merchant_dashboard'))

@app.route('/delete_product/<int:id>', methods=['POST'])
@merchant_required
def delete_product(id):
    product = Product.query.get_or_404(id)
    # Ensure product belongs to logged in merchant
    if product.store.merchant_id != session['user_id']:
        flash('Unauthorized.', 'danger')
        return redirect(url_for('merchant_dashboard'))
        
    db.session.delete(product)
    db.session.commit()
    flash('Product deleted.', 'info')
    return redirect(url_for('merchant_dashboard'))

@app.route('/update_order_status/<int:order_id>/<status>')
@merchant_required
def update_order_status(order_id, status):
    order = Order.query.get_or_404(order_id)
    # Ensure order belongs to logged in merchant
    if order.store.merchant_id != session['user_id']:
        flash('Unauthorized.', 'danger')
        return redirect(url_for('merchant_dashboard'))
    
    valid_statuses = ['Received', 'Preparing', 'Ready', 'Picked Up']
    if status in valid_statuses:
        order.status = status
        db.session.commit()
        flash(f'Order #{order.id} status updated to {status}.', 'success')
    
    return redirect(url_for('merchant_dashboard'))

if __name__ == '__main__':
    if not os.path.exists('food_ordering.db'):
        init_db()
    app.run(debug=True)
