from flask import Flask, render_template, request, redirect, url_for, flash
from models import db, Invoice, InvoiceItem
from datetime import datetime, timedelta
import os

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///invoice.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = 'your-secret-key-here'

db.init_app(app)

with app.app_context():
    db.create_all()

@app.route('/')
def index():
    return redirect(url_for('list_invoices'))

@app.route('/invoices')
def list_invoices():
    time_filter = request.args.get('filter', 'all')
    
    query = Invoice.query
    
    if time_filter == 'week':
        one_week_ago = datetime.utcnow() - timedelta(days=7)
        query = query.filter(Invoice.date_created >= one_week_ago)
    elif time_filter == 'month':
        one_month_ago = datetime.utcnow() - timedelta(days=30)
        query = query.filter(Invoice.date_created >= one_month_ago)
    
    invoices = query.order_by(Invoice.date_created.desc()).all()
    return render_template('invoices.html', invoices=invoices, current_filter=time_filter)

@app.route('/invoice/create', methods=['GET', 'POST'])
def create_invoice():
    if request.method == 'POST':
        try:
            # Parse form data
            invoice_data = {
                'invoice_number': request.form['invoice_number'],
                'customer_name': request.form['customer_name'],
                'customer_email': request.form['customer_email'],
                'customer_address': request.form['customer_address'],
                'due_date': datetime.strptime(request.form['due_date'], '%Y-%m-%d'),
                'tax_rate': float(request.form['tax_rate']),
                'discount': float(request.form['discount']),
                'notes': request.form['notes'],
                'paid': 'paid' in request.form
            }
            
            # Create invoice
            invoice = Invoice(**invoice_data)
            db.session.add(invoice)
            db.session.flush()  # To get the invoice ID
            
            # Add items
            item_descriptions = request.form.getlist('item_description[]')
            item_quantities = request.form.getlist('item_quantity[]')
            item_prices = request.form.getlist('item_price[]')
            
            for desc, qty, price in zip(item_descriptions, item_quantities, item_prices):
                if desc:  # Only add if description is not empty
                    item = InvoiceItem(
                        description=desc,
                        quantity=float(qty),
                        unit_price=float(price),
                        invoice_id=invoice.id
                    )
                    db.session.add(item)
            
            db.session.commit()
            flash('Invoice created successfully!', 'success')
            return redirect(url_for('view_invoice', invoice_id=invoice.id))
        except Exception as e:
            db.session.rollback()
            flash(f'Error creating invoice: {str(e)}', 'danger')
    
    # Generate a default invoice number (YYYYMMDD-001 format)
    today = datetime.now().strftime('%Y%m%d')
    last_invoice = Invoice.query.filter(Invoice.invoice_number.like(f'{today}%')).order_by(Invoice.invoice_number.desc()).first()
    if last_invoice:
        last_num = int(last_invoice.invoice_number.split('-')[-1])
        new_num = f"{today}-{last_num + 1:03d}"
    else:
        new_num = f"{today}-001"
    
    return render_template('create.html', default_invoice_number=new_num)

@app.route('/invoice/<int:invoice_id>')
def view_invoice(invoice_id):
    invoice = Invoice.query.get_or_404(invoice_id)
    return render_template('view.html', invoice=invoice)

@app.route('/invoice/<int:invoice_id>/edit', methods=['GET', 'POST'])
def edit_invoice(invoice_id):
    invoice = Invoice.query.get_or_404(invoice_id)
    
    if request.method == 'POST':
        try:
            # Update invoice fields
            invoice.invoice_number = request.form['invoice_number']
            invoice.customer_name = request.form['customer_name']
            invoice.customer_email = request.form['customer_email']
            invoice.customer_address = request.form['customer_address']
            invoice.due_date = datetime.strptime(request.form['due_date'], '%Y-%m-%d')
            invoice.tax_rate = float(request.form['tax_rate'])
            invoice.discount = float(request.form['discount'])
            invoice.notes = request.form['notes']
            invoice.paid = 'paid' in request.form
            
            # Clear existing items
            InvoiceItem.query.filter_by(invoice_id=invoice.id).delete()
            
            # Add updated items
            item_descriptions = request.form.getlist('item_description[]')
            item_quantities = request.form.getlist('item_quantity[]')
            item_prices = request.form.getlist('item_price[]')
            
            for desc, qty, price in zip(item_descriptions, item_quantities, item_prices):
                if desc:  # Only add if description is not empty
                    item = InvoiceItem(
                        description=desc,
                        quantity=float(qty),
                        unit_price=float(price),
                        invoice_id=invoice.id
                    )
                    db.session.add(item)
            
            db.session.commit()
            flash('Invoice updated successfully!', 'success')
            return redirect(url_for('view_invoice', invoice_id=invoice.id))
        except Exception as e:
            db.session.rollback()
            flash(f'Error updating invoice: {str(e)}', 'danger')
    
    return render_template('edit.html', invoice=invoice)

@app.route('/invoice/<int:invoice_id>/delete', methods=['POST'])
def delete_invoice(invoice_id):
    invoice = Invoice.query.get_or_404(invoice_id)
    db.session.delete(invoice)
    db.session.commit()
    flash('Invoice deleted successfully!', 'success')
    return redirect(url_for('list_invoices'))

if __name__ == '__main__':
    app.run(debug=True)