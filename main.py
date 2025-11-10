from flask import Flask, redirect, render_template, url_for, flash, session, request
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin, login_required, login_user, logout_user, LoginManager, current_user, fresh_login_required
from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileRequired, FileAllowed
from wtforms import StringField, PasswordField, ValidationError, SubmitField, FloatField, TextAreaField
from wtforms.validators import InputRequired
import time
import os
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = "jojo"
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///nile.sqlite3'
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

UPLOAD_FOLDER = 'static'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

db = SQLAlchemy(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# Models: use reasonable column lengths and types
class User(db.Model, UserMixin):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(50), nullable=False, default="user")

    def __init__(self, name, password, role="user"):
        self.name = name
        self.password = password
        self.role = role


class Product(db.Model):
    __tablename__ = 'products'
    id = db.Column(db.Integer, primary_key=True)
    # link product to user name (could also use user_id)
    name = db.Column(db.String(150), db.ForeignKey('users.name'))
    pname = db.Column(db.String(200))
    desc = db.Column(db.String(2000))
    price = db.Column(db.Float)
    review = db.Column(db.Boolean, default=None)
    ipath = db.Column(db.String(300))

    def __init__(self, name, pname, desc, price, review=None, ipath=None):
        self.name = name
        self.pname = pname
        self.desc = desc
        self.price = price
        self.review = review
        self.ipath = ipath


# Forms
class RegisterForm(FlaskForm):
    username = StringField(validators=[InputRequired()],
                           render_kw={"placeholder": "username"})
    password = PasswordField(validators=[InputRequired()],
                             render_kw={"placeholder": "password"})
    cpassword = PasswordField(validators=[InputRequired()],
                              render_kw={"placeholder": "confirm password"})
    submit = SubmitField("Sign Up")

    # WTForms custom validator must be named validate_<fieldname>
    def validate_username(self, username_field):
        user_found = User.query.filter_by(name=username_field.data).first()
        if user_found:
            raise ValidationError("User Already Exists")


class LoginForm(FlaskForm):
    username = StringField(validators=[InputRequired()],
                           render_kw={"placeholder": "username"})
    password = PasswordField(validators=[InputRequired()],
                             render_kw={"placeholder": "password"})
    submit = SubmitField("Log In")


class UploadProductForm(FlaskForm):
    pname = StringField(validators=[InputRequired()],
                        render_kw={"placeholder": "Product Name"})
    desc = TextAreaField(validators=[InputRequired()],
                         render_kw={"placeholder": "description of the product"})
    price = FloatField(validators=[InputRequired()],
                       render_kw={"placeholder": "Price of the product"})
    image = FileField('Product Image', validators=[
        FileAllowed(['jpg', 'png', 'jpeg', 'gif', 'webp'], 'Images only!')
    ])
    submit = SubmitField("UPLOAD")


# Helpers
def save_image(form_image):
    """Save uploaded image to the configured UPLOAD_FOLDER and return a URL path for templates."""
    if form_image and getattr(form_image, 'filename', None):
        original_filename = secure_filename(form_image.filename)
        file_extension = os.path.splitext(original_filename)[1]

        timestamp = time.strftime("%Y%m%d_%H%M%S")
        new_filename = f"{timestamp}{file_extension}"

        uploads_dir = os.path.join(app.root_path, app.config['UPLOAD_FOLDER'])
        os.makedirs(uploads_dir, exist_ok=True)

        file_path = os.path.join(uploads_dir, new_filename)
        form_image.save(file_path)

        # Return a path that can be used in templates: "/static/filename"
        return f"/{app.config['UPLOAD_FOLDER']}/{new_filename}"

    return None


def dictpro(all_products):
    """Return list of product dicts safe for templates (don't mutate DB fields)."""
    P = []
    for i in all_products:
        desc = i.desc or ""
        short_desc = desc if len(desc) <= 120 else desc[:120] + "...."
        p = {
            "name": i.name,
            "pname": i.pname,
            "desc": short_desc,
            "price": i.price,
            "ipath": i.ipath,
            "review": i.review,
            "id": i.id
        }
        P.append(p)
    return P


# Routes
@app.route('/')
def home():
    all_products = Product.query.all()
    cards = dictpro(all_products)

    tag = request.args.get("tag")
    if tag:
        filtered = Product.query.filter(
            (Product.name.ilike(f"%{tag}%")) | (Product.desc.ilike(f"%{tag}%"))
        ).all()
        fcards = dictpro(filtered)
        return render_template("index.html", cards=fcards)

    return render_template("index.html", cards=cards)


@app.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()
    if current_user.is_authenticated:
        flash("Already logged in!")
        return redirect(url_for("home"))

    if form.validate_on_submit():
        username = form.username.data
        password = form.password.data
        user = User.query.filter_by(name=username).first()
        if user and user.password == password:
            login_user(user)
            flash("Logged in Successfully!")
            return redirect(url_for("home"))
        elif user:
            flash("Incorrect Password!")
        else:
            flash("User not found!")
    return render_template("login.html", form=form)


@app.route('/register', methods=['GET', 'POST'])
def register():
    form = RegisterForm()
    if current_user.is_authenticated:
        flash("You have to logout first to register yourself!")
        return redirect(url_for("home"))

    if form.validate_on_submit():
        name = form.username.data
        password = form.password.data
        cpassword = form.cpassword.data

        user = User.query.filter_by(name=name).first()
        if not user:
            if cpassword == password:
                user = User(name=name, password=password, role="user")
                db.session.add(user)
                db.session.commit()
                flash("Registered Successful! Please login to continue")
                return redirect(url_for("login"))
            else:
                flash("Confirm Password does not match!")
        else:
            flash("User is Already Registered!")
    return render_template("register.html", form=form)


@app.route('/addproduct', methods=['GET', 'POST'])
@login_required
def addproduct():
    # Only sellers and admins can add products
    if not (current_user.role == "seller" or current_user.role == "admin"):
        flash("You can not Access this Page!")
        return redirect(url_for("home"))

    form = UploadProductForm()
    if form.validate_on_submit():
        pname = form.pname.data
        desc = form.desc.data
        price = form.price.data
        ipath = None
        if form.image.data:
            ipath = save_image(form.image.data)

        pro = Product(name=current_user.name, pname=pname, desc=desc, price=price, review=None, ipath=ipath)
        db.session.add(pro)
        db.session.commit()

        flash("Uploaded successfully")
        return redirect(url_for("home"))

    return render_template("addproduct.html", form=form)


@app.route('/product/<int:id>', methods=['GET', 'POST'])
def viewproduct(id):
    i = Product.query.get_or_404(id)
    p = {"name": i.name, "pname": i.pname, "desc": i.desc, "price": i.price, "ipath": i.ipath, "review": i.review, "id": i.id}
    return render_template("product.html", data=p)


@app.route('/buy/<int:id>', methods=['GET', 'POST'])
@login_required
def buyitem(id):
    i = Product.query.get_or_404(id)
    flash("You just ordered the item!")
    return redirect(url_for("home"))  # change to real order flow later


@app.route('/orders', methods=['GET', 'POST'])
@login_required
def orders():
    # placeholder — implement order model later
    flash("Orders page not implemented yet")
    return redirect(url_for("home"))


@app.route('/admin', methods=["POST", "GET"])
@login_required
def admin():
    if current_user.is_authenticated and current_user.role == "admin":
        all_products = Product.query.all()
        cards = dictpro(all_products)
        return render_template("admin.html", cards=cards)
    else:
        flash("Access Denied to Admin Portal")
        return redirect(url_for("home"))


@app.route('/admin/login', methods=['GET', 'POST'])
def adminlogin():
    if current_user.is_authenticated and current_user.role == "admin":
        return redirect(url_for("admin"))

    form = LoginForm()
    if form.validate_on_submit():
        username = form.username.data
        password = form.password.data
        user = User.query.filter_by(name=username, role="admin").first()
        if user and user.password == password:
            login_user(user)
            flash("Admin logged in Successfully!")
            return redirect(url_for("admin"))
        elif user:
            flash("Incorrect Password!")
        else:
            flash("Admin not found!")
    return render_template("admin_login.html", form=form)


@app.route('/admin/register', methods=['GET', 'POST'])
def adminregister():
    form = RegisterForm()
    if form.validate_on_submit():
        name = form.username.data
        password = form.password.data
        cpassword = form.cpassword.data

        user = User.query.filter_by(name=name).first()
        if not user:
            if cpassword == password:
                user = User(name=name, password=password, role="admin")
                db.session.add(user)
                db.session.commit()
                flash("Admin Registered Successful! Please login to continue")
                return redirect(url_for("adminlogin"))
            else:
                flash("Confirm Password does not match!")
        else:
            flash("Username is Already Registered!")
    return render_template("admin_register.html", form=form)


@app.route('/admin/edit', methods=["POST", "GET"])
@login_required
def adminedit():
    if current_user.is_authenticated and current_user.role == "admin":
        all_products = Product.query.all()
        cards = dictpro(all_products)
        return render_template("admin_edit.html", cards=cards)
    else:
        flash("Access Denied to Admin Portal")
        return redirect(url_for("home"))


@app.route('/admin/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def admineditpost(id):
    if not (current_user.is_authenticated and current_user.role == "admin"):
        flash("Access Denied to Admin Portal")
        return redirect(url_for("home"))

    product = Product.query.get_or_404(id)
    form = UploadProductForm(obj=product)
    if form.validate_on_submit():
        # update product fields
        product.pname = form.pname.data
        product.desc = form.desc.data
        product.price = form.price.data
        if form.image.data:
            product.ipath = save_image(form.image.data)
        db.session.commit()
        flash("Details Updated!")
        return redirect(url_for("adminedit"))

    return render_template("addproduct.html", form=form)


@app.route('/admin/delete/<int:id>', methods=['POST', 'GET'])
@login_required
def delete(id):
    if not (current_user.is_authenticated and current_user.role == "admin"):
        flash("Access Denied to Admin Portal")
        return redirect(url_for("home"))

    product = Product.query.filter_by(id=id).first()
    if product:
        db.session.delete(product)
        db.session.commit()
        return redirect(url_for("adminedit"))
    else:
        flash("Product not found")
        return redirect(url_for("adminedit"))


@app.route('/seller', methods=['GET', 'POST'])
def seller():
    form = RegisterForm()
    if form.validate_on_submit():
        username = form.username.data
        password = form.password.data
        cpassword = form.cpassword.data
        if cpassword == password:
            user = User.query.filter_by(name=username).first()
            if not user:
                us = User(name=username, password=password, role="seller")
                db.session.add(us)
                db.session.commit()
                flash("Seller Registered Successfully! You can Login in now")
                return redirect(url_for("login"))
            else:
                if user.role == "seller":
                    flash("Seller Already Registered!")
                else:
                    user.role = "seller"
                    db.session.commit()
                    flash("Seller Registered Successfully! You can Login in now")
                    logout_user()
                    return redirect(url_for("login"))
        else:
            flash("Confirm Password does not match!")
    return render_template("seller.html", form=form)


@app.route('/logout', methods=['GET', 'POST'])
@login_required
def logout():
    logout_user()
    flash("Logged Out Successfully!")
    return redirect(url_for("home"))


if __name__ == "__main__":
    # create DB inside app context and start server
    with app.app_context():
        db.create_all()
    app.run(debug=True)

# --- Minimal cart & orders support (paste into main.py) ---

class CartItem(db.Model):
    __tablename__ = 'cart_items'
    id = db.Column(db.Integer, primary_key=True)
    user_name = db.Column(db.String(150), db.ForeignKey('users.name'), nullable=False)
    product_id = db.Column(db.Integer, nullable=False)
    qty = db.Column(db.Integer, default=1)

    def __init__(self, user_name, product_id, qty=1):
        self.user_name = user_name
        self.product_id = product_id
        self.qty = qty

class Order(db.Model):
    __tablename__ = 'orders'
    id = db.Column(db.Integer, primary_key=True)
    user_name = db.Column(db.String(150), db.ForeignKey('users.name'), nullable=False)
    created_at = db.Column(db.DateTime, default=db.func.now())
    items = db.Column(db.String(2000))  # simple JSON-like string of items for demo
    status = db.Column(db.String(50), default='placed')

    def __init__(self, user_name, items, status='placed'):
        self.user_name = user_name
        self.items = items
        self.status = status

# Add product to cart
@app.route('/cart/add/<int:product_id>', methods=['POST','GET'])
@login_required
def cart_add(product_id):
    # default qty = 1; in real app get qty from form
    ci = CartItem(user_name=current_user.name, product_id=product_id, qty=1)
    db.session.add(ci)
    db.session.commit()
    flash("Added to cart")
    return redirect(url_for('cart'))

# View cart
@app.route('/cart', methods=['GET','POST'])
@login_required
def cart():
    items = CartItem.query.filter_by(user_name=current_user.name).all()
    cart_display = []
    total = 0
    for it in items:
        prod = Product.query.get(it.product_id)
        if prod:
            cart_display.append({'cart_id': it.id, 'product': prod, 'qty': it.qty})
            total += (prod.price or 0) * it.qty
    return render_template('cart.html', items=cart_display, total=total)

# Remove cart item
@app.route('/cart/remove/<int:cart_id>', methods=['POST','GET'])
@login_required
def cart_remove(cart_id):
    ci = CartItem.query.get_or_404(cart_id)
    if ci.user_name != current_user.name and current_user.role != 'admin':
        flash("Not allowed")
        return redirect(url_for('cart'))
    db.session.delete(ci)
    db.session.commit()
    flash("Removed item")
    return redirect(url_for('cart'))

# Checkout -> create an order from cart items (simple)
@app.route('/cart/checkout', methods=['POST','GET'])
@login_required
def cart_checkout():
    items = CartItem.query.filter_by(user_name=current_user.name).all()
    if not items:
        flash("Cart is empty")
        return redirect(url_for('cart'))
    # Create a simple string summary; in real app serialize JSON
    item_list = []
    for it in items:
        prod = Product.query.get(it.product_id)
        if prod:
            item_list.append(f"{prod.pname} x{it.qty}")
    items_str = "; ".join(item_list)
    order = Order(user_name=current_user.name, items=items_str)
    # clear cart
    for it in items:
        db.session.delete(it)
    db.session.add(order)
    db.session.commit()
    flash("Order placed")
    return redirect(url_for('orders'))

# Profile page
@app.route('/profile', methods=['GET'])
@login_required
def profile():
    # show user info, their products, and recent orders
    my_products = Product.query.filter_by(name=current_user.name).all()
    my_orders = Order.query.filter_by(user_name=current_user.name).order_by(Order.created_at.desc()).all()
    return render_template('profile.html', user=current_user, products=my_products, orders=my_orders)

# Orders page (user's orders or admin view)
@app.route('/orders', methods=['GET'])
@login_required
def orders():
    if current_user.role == 'admin':
        all_orders = Order.query.order_by(Order.created_at.desc()).all()
        return render_template('orders.html', orders=all_orders, admin=True)
    else:
        my_orders = Order.query.filter_by(user_name=current_user.name).order_by(Order.created_at.desc()).all()
        return render_template('orders.html', orders=my_orders, admin=False)
