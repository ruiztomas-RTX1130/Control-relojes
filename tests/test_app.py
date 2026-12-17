import os
import tempfile
import unittest

_tmp = tempfile.TemporaryDirectory()
os.environ['DATABASE'] = os.path.join(_tmp.name, 'test.db')
os.environ['SECRET_KEY'] = 'clave-de-pruebas'
from app import app, get_db  # noqa: E402


class InventarioTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        with app.app_context():
            db = get_db()
            db.execute('DELETE FROM movimientos')
            db.execute('DELETE FROM relojes')
            db.commit()
        with self.client.session_transaction() as sess:
            sess['csrf_token'] = 'prueba'

    def post(self, url, **kwargs):
        return self.client.post(url, data={'csrf_token': 'prueba', **kwargs}, follow_redirects=True)

    def test_inicio_y_csrf(self):
        self.assertEqual(self.client.get('/').status_code, 200)
        self.assertEqual(self.client.post('/relojes', data={}).status_code, 400)

    def test_flujo_inventario(self):
        r = self.post('/relojes', referencia='CAS-001', marca='Casio', modelo='F91W', precio='85000')
        self.assertIn(b'Reloj creado', r.data)
        with app.app_context():
            reloj_id = get_db().execute('SELECT id FROM relojes').fetchone()['id']
        self.post('/movimientos', reloj_id=str(reloj_id), tipo='entrada', cantidad='8', responsable='Ana')
        self.post('/movimientos', reloj_id=str(reloj_id), tipo='salida', cantidad='3', responsable='Ana')
        error = self.post('/movimientos', reloj_id=str(reloj_id), tipo='salida', cantidad='20', responsable='Ana')
        self.assertIn(b'no hay suficientes unidades', error.data)
        with app.app_context():
            db = get_db()
            self.assertEqual(db.execute('SELECT stock FROM relojes').fetchone()['stock'], 5)
            self.assertEqual(db.execute('SELECT COUNT(*) AS c FROM movimientos').fetchone()['c'], 2)
        self.assertEqual(self.client.get('/historial?tipo=entrada').status_code, 200)
        csv_response = self.client.get('/exportar.csv')
        self.assertEqual(csv_response.status_code, 200)
        self.assertIn('CAS-001', csv_response.get_data(as_text=True))

    def test_validaciones(self):
        self.post('/relojes', referencia='CAS-001', marca='Casio', modelo='F91W', precio='40000')
        r = self.post('/relojes', referencia='CAS-001', marca='Casio', modelo='F91W', precio='40000')
        self.assertIn(b'Ya existe', r.data)
        r = self.post('/movimientos', reloj_id='1', tipo='entrada', cantidad='-2', responsable='Ana')
        self.assertIn(b'cantidad positiva', r.data)


if __name__ == '__main__':
    unittest.main()
