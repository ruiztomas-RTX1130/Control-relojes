"""Control de inventario de relojes: aplicación didáctica Flask + SQLite."""
import csv
import io
import os
import secrets
import sqlite3
from datetime import datetime
from functools import wraps
from zoneinfo import ZoneInfo

from flask import Flask, Response, abort, flash, g, redirect, render_template, request, session, url_for

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'solo-desarrollo-cambiar-antes-de-publicar')
app.config['DATABASE'] = os.environ.get('DATABASE', os.path.join(app.instance_path, 'inventario.db'))
os.makedirs(os.path.dirname(app.config['DATABASE']), exist_ok=True)


def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(app.config['DATABASE'], timeout=10)
        g.db.row_factory = sqlite3.Row
        g.db.execute('PRAGMA foreign_keys = ON')
    return g.db


@app.teardown_appcontext
def close_db(error=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()


def init_db():
    with app.app_context():
        db = get_db()
        db.executescript('''
            CREATE TABLE IF NOT EXISTS relojes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                referencia TEXT NOT NULL UNIQUE,
                marca TEXT NOT NULL,
                modelo TEXT NOT NULL,
                precio_cop INTEGER NOT NULL DEFAULT 0 CHECK(precio_cop >= 0),
                stock INTEGER NOT NULL DEFAULT 0 CHECK(stock >= 0)
            );
            CREATE TABLE IF NOT EXISTS movimientos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                reloj_id INTEGER NOT NULL REFERENCES relojes(id),
                tipo TEXT NOT NULL CHECK(tipo IN ('entrada', 'salida')),
                cantidad INTEGER NOT NULL CHECK(cantidad > 0),
                fecha TEXT NOT NULL,
                responsable TEXT NOT NULL,
                nota TEXT NOT NULL DEFAULT ''
            );
        ''')
        db.commit()


@app.before_request
def csrf_protection():
    if 'csrf_token' not in session:
        session['csrf_token'] = secrets.token_hex(24)
    if request.method == 'POST' and request.form.get('csrf_token') != session['csrf_token']:
        abort(400, description='Formulario inválido. Actualiza la página y vuelve a intentarlo.')


@app.context_processor
def inject_helpers():
    return {'csrf_token': session.get('csrf_token', ''), 'cop': lambda n: f"${n:,.0f}".replace(',', '.')}


@app.route('/')
def inicio():
    db = get_db()
    q = request.args.get('q', '').strip()[:100]
    relojes = db.execute('''SELECT * FROM relojes WHERE referencia LIKE ? OR marca LIKE ? OR modelo LIKE ? ORDER BY marca, modelo''',
                         tuple([f'%{q}%'] * 3)).fetchall()
    resumen = db.execute('SELECT COUNT(*) referencias, COALESCE(SUM(stock),0) unidades, COALESCE(SUM(stock * precio_cop),0) valor FROM relojes').fetchone()
    ultimos = db.execute('''SELECT m.*, r.referencia, r.marca, r.modelo FROM movimientos m
                           JOIN relojes r ON r.id=m.reloj_id ORDER BY m.id DESC LIMIT 8''').fetchall()
    return render_template('index.html', relojes=relojes, resumen=resumen, ultimos=ultimos, q=q)


@app.post('/relojes')
def crear_reloj():
    referencia = request.form.get('referencia', '').strip().upper()[:40]
    marca = request.form.get('marca', '').strip()[:70]
    modelo = request.form.get('modelo', '').strip()[:90]
    try:
        precio = int(request.form.get('precio', ''))
        if precio < 0: raise ValueError
    except ValueError:
        flash('El precio debe ser un número entero igual o superior a cero.', 'error')
        return redirect(url_for('inicio'))
    if not referencia or not marca or not modelo:
        flash('Referencia, marca y modelo son obligatorios.', 'error')
        return redirect(url_for('inicio'))
    try:
        db = get_db()
        db.execute('INSERT INTO relojes (referencia,marca,modelo,precio_cop) VALUES (?,?,?,?)',
                   (referencia, marca, modelo, precio))
        db.commit()
        flash('Reloj creado. Ahora registra una entrada de unidades.', 'success')
    except sqlite3.IntegrityError:
        flash('Ya existe un reloj con esa referencia.', 'error')
    return redirect(url_for('inicio'))


@app.post('/movimientos')
def crear_movimiento():
    try:
        reloj_id = int(request.form.get('reloj_id', ''))
        cantidad = int(request.form.get('cantidad', ''))
    except ValueError:
        flash('Selecciona un reloj e introduce una cantidad válida.', 'error')
        return redirect(url_for('inicio'))
    tipo = request.form.get('tipo')
    responsable = request.form.get('responsable', '').strip()[:80]
    nota = request.form.get('nota', '').strip()[:250]
    if tipo not in ('entrada', 'salida') or cantidad <= 0 or not responsable:
        flash('Indica tipo, cantidad positiva y responsable.', 'error')
        return redirect(url_for('inicio'))
    db = get_db()
    try:
        with db:
            if tipo == 'entrada':
                cur = db.execute('UPDATE relojes SET stock=stock+? WHERE id=?', (cantidad, reloj_id))
            else:
                cur = db.execute('UPDATE relojes SET stock=stock-? WHERE id=? AND stock>=?', (cantidad, reloj_id, cantidad))
            if cur.rowcount != 1:
                raise ValueError('No existe el reloj o no hay suficientes unidades en inventario.')
            fecha = datetime.now(ZoneInfo('America/Bogota')).strftime('%Y-%m-%d %H:%M:%S')
            db.execute('INSERT INTO movimientos (reloj_id,tipo,cantidad,fecha,responsable,nota) VALUES (?,?,?,?,?,?)',
                       (reloj_id, tipo, cantidad, fecha, responsable, nota))
        flash(f'{tipo.capitalize()} de {cantidad} unidad(es) registrada correctamente.', 'success')
    except (ValueError, sqlite3.IntegrityError, OverflowError) as error:
        flash(str(error), 'error')
    return redirect(url_for('inicio'))


@app.route('/historial')
def historial():
    tipo = request.args.get('tipo', '')
    if tipo not in ('entrada', 'salida'): tipo = ''
    db = get_db()
    sql = '''SELECT m.*, r.referencia, r.marca, r.modelo FROM movimientos m
             JOIN relojes r ON r.id=m.reloj_id'''
    datos = db.execute(sql + (' WHERE m.tipo=?' if tipo else '') + ' ORDER BY m.id DESC LIMIT 500',
                       (tipo,) if tipo else ()).fetchall()
    return render_template('historial.html', movimientos=datos, tipo=tipo)


@app.route('/exportar.csv')
def exportar():
    db = get_db()
    rows = db.execute('''SELECT m.fecha, m.tipo, r.referencia, r.marca, r.modelo, m.cantidad,
                        m.responsable, m.nota FROM movimientos m JOIN relojes r ON r.id=m.reloj_id ORDER BY m.id DESC''').fetchall()
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(['Fecha (Bogotá)', 'Tipo', 'Referencia', 'Marca', 'Modelo', 'Cantidad', 'Responsable', 'Nota'])
    for row in rows:
        writer.writerow(list(row))
    return Response('\ufeff' + buffer.getvalue(), mimetype='text/csv; charset=utf-8',
                    headers={'Content-Disposition': 'attachment; filename=movimientos_relojes.csv'})


init_db()

if __name__ == '__main__':
    app.run(debug=os.getenv('FLASK_DEBUG') == '1')
