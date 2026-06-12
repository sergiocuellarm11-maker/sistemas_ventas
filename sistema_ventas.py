import io
import sqlite3 as sql
import csv
import json
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash, Response

app = Flask(__name__)
app.secret_key = "mi_clave_secreta_para_alertas_y_seguridad"
DATABASE = "sistema_ventas.db"

# ==========================================
# 🏠 INICIALIZACIÓN DE BASES DE DATOS
# ==========================================

def inicializar_tablas():
    """Crea todas las tablas necesarias si no existen."""
    conexion = sql.connect(DATABASE)
    cursor = conexion.cursor()
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS productos(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT NOT NULL UNIQUE,
        cantidad REAL NOT NULL,
        precio REAL NOT NULL,
        total REAL NOT NULL
    )
    """)
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS clientes(          
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT NOT NULL UNIQUE,
        telefono TEXT NOT NULL
    )
    """)
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS ventas(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        cliente_id INTEGER NOT NULL,
        fecha TEXT NOT NULL,
        total REAL NOT NULL,
        FOREIGN KEY (cliente_id) REFERENCES clientes(id)
    )
    """)
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS detalle_ventas(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        venta_id INTEGER NOT NULL,
        producto_id INTEGER NOT NULL,
        cantidad INTEGER NOT NULL,
        precio_unitario REAL NOT NULL,
        FOREIGN KEY (venta_id) REFERENCES ventas(id),
        FOREIGN KEY (producto_id) REFERENCES productos(id)
    )
    """)
    
    conexion.commit()
    conexion.close()

inicializar_tablas()


# ==========================================
# 🛒 VISTA PRINCIPAL (INDEX)
# ==========================================

@app.route('/')
def index():
    conexion = sql.connect(DATABASE)
    cursor = conexion.cursor()
    
    cursor.execute("SELECT id, nombre, precio, cantidad, total FROM productos")
    productos = cursor.fetchall()
    
    cursor.execute("SELECT SUM(total) FROM productos")
    resultado = cursor.fetchone()
    gran_total = resultado[0] if resultado[0] is not None else 0.0
    
    conexion.close()
    return render_template('index.html', productos=productos, gran_total=gran_total)


# ==========================================
# 📦 CONTROLADOR DE PRODUCTOS
# ==========================================

@app.route('/agregar_producto', methods=['POST'])
def agregar_producto():
    nombre = request.form.get('nombre').strip().upper()
    cantidad = int(request.form.get('cantidad'))
    precio = float(request.form.get('precio'))
    total = precio * cantidad
    
    conexion = sql.connect(DATABASE)
    cursor = conexion.cursor()
    try:
        cursor.execute("INSERT INTO productos (nombre, cantidad, precio, total) VALUES (?,?,?,?)", 
            (nombre, cantidad, precio, total))
        conexion.commit()
        flash(f"Producto {nombre} agregado correctamente al inventario.")
    except sql.IntegrityError:
        flash(f"ERROR: El producto: {nombre} ya se encuentra en el inventario.")
    finally:
        conexion.close()
    return redirect(url_for('index'))


@app.route('/actualizar_producto', methods=['POST'])
def actualizar_productos():
    nombre = request.form.get('nombre').strip().upper()
    nueva_cantidad = int(request.form.get('cantidad'))
    nuevo_precio = float(request.form.get('precio'))
    nuevo_total = nuevo_precio * nueva_cantidad
    
    conexion = sql.connect(DATABASE)
    cursor = conexion.cursor()
    cursor.execute("SELECT * FROM productos WHERE nombre = ?", (nombre,))
    
    if cursor.fetchone() is None:
        flash(f"ERROR: El producto {nombre} No existe en el inventario.")
    else: 
        cursor.execute("UPDATE productos SET precio=?, cantidad=?, total=? WHERE nombre=?",
            (nuevo_precio, nueva_cantidad, nuevo_total, nombre))
        conexion.commit()
        flash(f"Producto {nombre} actualizado correctamente.")
        
    conexion.close()
    return redirect(url_for('index'))


@app.route('/eliminar_producto/<int:id>')
def eliminar_productos(id):
    conexion = sql.connect(DATABASE)
    cursor = conexion.cursor()
    cursor.execute("DELETE FROM productos WHERE id=?", (id,))
    conexion.commit()
    conexion.close()
    return redirect(url_for('index'))


# ==========================================
# 👥 CONTROLADOR DE CLIENTES
# ==========================================

@app.route("/agregar_cliente", methods=['POST'])
def agregar_clientes():
    nombre_cliente = request.form.get('nombre_cliente').strip().upper()
    telefono = request.form.get('telefono')
    
    conexion = sql.connect(DATABASE)
    cursor = conexion.cursor()
    try:
        cursor.execute("INSERT INTO clientes (nombre, telefono) VALUES (?,?)", (nombre_cliente, telefono))
        conexion.commit()
        flash(f"El cliente {nombre_cliente} fue agregado al sistema correctamente.")
    except sql.IntegrityError:
        flash(f"El cliente {nombre_cliente} ya se encuentra registrado en el sistema.")
    finally:
        conexion.close()
    return redirect(url_for('index'))


@app.route('/eliminar_cliente/<int:id>')
def eliminar_clientes(id):
    conexion = sql.connect(DATABASE)
    cursor = conexion.cursor()
    cursor.execute("DELETE FROM clientes WHERE id= ?", (id,))
    conexion.commit()
    conexion.close()
    return redirect(url_for('index'))


@app.route('/actualizar_cliente', methods=['POST'])
def actualizar_clientes():
    nombre_cliente = request.form.get('nombre_cliente').strip().upper()
    nuevo_nombre = request.form.get('nuevo_nombre').strip().upper()
    nuevo_telefono = request.form.get('nuevo_telefono')
    
    conexion = sql.connect(DATABASE)
    cursor = conexion.cursor()
    cursor.execute("SELECT * FROM clientes WHERE nombre = ?", (nombre_cliente,))
    
    if cursor.fetchone() is None:
        flash(f"ERROR: El cliente '{nombre_cliente}' no existe en la base de datos.")
    else: 
        cursor.execute("UPDATE clientes SET nombre=?, telefono=? WHERE nombre=?", 
            (nuevo_nombre, nuevo_telefono, nombre_cliente))
        conexion.commit()
        flash(f"Cliente '{nuevo_nombre}' actualizado correctamente.")
        
    conexion.close()
    return redirect(url_for('index'))


# ==========================================
# 💰 CONTROLADOR DE VENTAS Y LOGÍSTICA
# ==========================================

@app.route('/registrar_venta', methods=['POST'])
def registrar_venta():
    cliente_id = request.form.get('cliente_id')
    fecha = request.form.get('fecha')
    producto_id = request.form.get('producto_id')
    cantidad = int(request.form.get('cantidad'))
    precio_unitario = float(request.form.get('precio_unitario'))
    
    total = cantidad * precio_unitario

    conexion = sql.connect(DATABASE)
    cursor = conexion.cursor()
    
    try:
        cursor.execute("""
            INSERT INTO ventas (cliente_id, fecha, total) 
            VALUES (?, ?, ?)
        """, (cliente_id, fecha, total))
        
        venta_id = cursor.lastrowid
        
        registrar_detalle_venta(cursor, venta_id, producto_id, quantity=cantidad, price=precio_unitario)
        actualizar_inventario(cursor, producto_id, cantidad)
        
        conexion.commit()
        flash("Venta, detalles e inventario procesados correctamente.")
        
    except sql.Error as e:
        conexion.rollback()
        flash(f"Error al registrar la venta: {e}")
    finally:
        conexion.close()
        
    return redirect(url_for('index'))


def registrar_detalle_venta(cursor, venta_id, producto_id, quantity, price):
    cursor.execute("""
        INSERT INTO detalle_ventas (venta_id, producto_id, cantidad, precio_unitario)
        VALUES (?, ?, ?, ?)
    """, (venta_id, producto_id, quantity, price))


def actualizar_inventario(cursor, producto_id, cantidad):
    # Corrección matemática para que SQLite calcule el total correctamente en base al nuevo stock decrecido
    cursor.execute("""
        UPDATE productos 
        SET cantidad = cantidad - ?,
            total = (cantidad - ?) * precio
        WHERE id = ?
    """, (cantidad, cantidad, producto_id))


# ==========================================
# 📊 GENERADOR DE REPORTES DE HISTORIAL
# ==========================================

@app.route('/reporte/txt')
def reporte_txt():
    conexion = sql.connect(DATABASE)
    cursor = conexion.cursor()
    cursor.execute("""
        SELECT v.id, v.fecha, c.nombre, p.nombre, dv.cantidad, dv.precio_unitario, (dv.cantidad * dv.precio_unitario)
        FROM ventas v
        INNER JOIN clientes c ON v.cliente_id = c.id
        INNER JOIN detalle_ventas dv ON v.id = dv.venta_id
        INNER JOIN productos p ON dv.producto_id = p.id
        ORDER BY v.id DESC
    """)
    ventas_completas = cursor.fetchall()
    conexion.close()

    output = io.StringIO()
    output.write("=================================================================================\n")
    output.write("                          REPORTE GENERAL DE VENTAS                              \n")
    output.write("=================================================================================\n")
    output.write(f"{'N° VENTA':<10}{'FECHA':<12}{'CLIENTE':<18}{'PRODUCTO':<18}{'CANT.':<7}{'P.UNIT':<10}{'TOTAL':<10}\n")
    output.write("-" * 85 + "\n")
    
    for v in ventas_completas:
        output.write(f"{v[0]:<10}{v[1]:<12}{v[2]:<18}{v[3]:<18}{v[4]:<7}${v[5]:>8.2f}  ${v[6]:>8.2f}\n")

    res = Response(output.getvalue(), mimetype="text/plain")
    res.headers["Content-Disposition"] = "attachment; filename=reporte_ventas_general.txt"
    return res


@app.route('/reporte/csv')
def reporte_csv():
    conexion = sql.connect(DATABASE)
    cursor = conexion.cursor()
    cursor.execute("""
        SELECT v.id, v.fecha, c.nombre, p.nombre, dv.cantidad, dv.precio_unitario, (dv.cantidad * dv.precio_unitario)
        FROM ventas v
        INNER JOIN clientes c ON v.cliente_id = c.id
        INNER JOIN detalle_ventas dv ON v.id = dv.venta_id
        INNER JOIN productos p ON dv.producto_id = p.id
        ORDER BY v.id DESC
    """)
    ventas_completas = cursor.fetchall()
    conexion.close()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['Num Venta', 'Fecha', 'Cliente', 'Producto', 'Cantidad', 'Precio Unitario', 'Subtotal'])
    
    for v in ventas_completas:
        writer.writerow([v[0], v[1], v[2], v[3], v[4], v[5], v[6]])

    res = Response(output.getvalue(), mimetype="text/csv")
    res.headers["Content-Disposition"] = "attachment; filename=reporte_ventas_general.csv"
    return res


@app.route('/reporte/json')
def reporte_json():
    conexion = sql.connect(DATABASE)
    cursor = conexion.cursor()
    cursor.execute("""
        SELECT v.id, v.fecha, c.nombre, c.telefono, p.nombre, dv.cantidad, dv.precio_unitario, (dv.cantidad * dv.precio_unitario)
        FROM ventas v
        INNER JOIN clientes c ON v.cliente_id = c.id
        INNER JOIN detalle_ventas dv ON v.id = dv.venta_id
        INNER JOIN productos p ON dv.producto_id = p.id
        ORDER BY v.id DESC
    """)
    ventas_completas = cursor.fetchall()
    conexion.close()

    lista_ventas = []
    for v in ventas_completas:
        lista_ventas.append({
            "num_venta": v[0],
            "fecha": v[1],
            "cliente": {"nombre": v[2], "telefono": v[3]},
            "producto_vendido": v[4],
            "cantidad": v[5],
            "precio_unitario": v[6],
            "total_linea": v[7]
        })

    json_data = json.dumps(lista_ventas, indent=4, ensure_ascii=False)
    res = Response(json_data, mimetype="application/json")
    res.headers["Content-Disposition"] = "attachment; filename=reporte_ventas_general.json"
    return res

if __name__ == '__main__':
    app.run(debug=True)