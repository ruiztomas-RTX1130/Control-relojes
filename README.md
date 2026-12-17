# TEMPO | Registro de entrada y salida de relojes

Proyecto educativo de inventario para una microempresa colombiana. Construido con **Python, Flask, SQLite, HTML y CSS**.

## Qué hace

- Crea referencias de relojes: código, marca, modelo y precio en pesos colombianos (COP).
- Registra entradas y salidas por unidades, con responsable, nota y fecha local de Bogotá.
- Actualiza el stock y bloquea las salidas que superen las existencias.
- Muestra el número de referencias, unidades disponibles y valor estimado del inventario.
- Busca relojes, muestra avisos de stock bajo (1 a 4) y permite consultar movimientos.
- Exporta todo el historial a CSV, compatible con hojas de cálculo.

> **Importante:** es una versión educativa para uso **local**. Antes de publicar un sitio accesible por Internet, añade cuentas de usuario, control de permisos, copias de seguridad, HTTPS y una clave secreta segura. No subas la base de datos real ni datos personales a GitHub.

## Requisitos

- Python 3.10 o superior recomendado.
- Git (solo si vas a publicarlo en GitHub).

## Instalación en Windows (PowerShell)

```powershell
cd control_relojes
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

## Instalación en Linux / macOS

```bash
cd control_relojes
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Abre **http://127.0.0.1:5000/** en tu navegador. Si el puerto está ocupado puedes usar `flask --app app run --port 5050`.

Los datos se almacenan en `instance/inventario.db` y se conservan entre reinicios. El fichero se ignora en Git.

## Prueba guiada de uso

1. En **Nuevo reloj**, añade referencia `CAS-001`, marca `Casio`, modelo `F-91W` y precio `85000`.
2. En **Registrar movimiento**, elige ese reloj, tipo **Entrada**, cantidad `10` y responsable `Ana`.
3. Vuelve a registrar tipo **Salida**, cantidad `3`.
4. Verás **7 unidades** disponibles y un valor estimado de **$595.000 COP**.
5. Intenta una salida de 20 unidades: la aplicación la rechaza para evitar stock negativo.
6. Entra en **Historial** y prueba **Exportar CSV**.

## Organización

```text
control_relojes/
├── app.py                  # Rutas, validaciones y SQLite
├── requirements.txt        # Dependencias
├── templates/
│   ├── base.html           # Estructura común
│   ├── index.html          # Formularios, catálogo y dashboard
│   └── historial.html      # Entradas y salidas
├── static/
│   └── style.css           # Diseño adaptable
├── tests/
│   └── test_app.py         # Pruebas de inventario
├── .gitignore              # Exclusiones de Git
└── README.md               # Este manual
```

## Cómo trabaja internamente

**1. Base de datos:** `init_db()` crea dos tablas SQLite si no existen. `relojes` almacena cada referencia y su stock, y `movimientos` guarda cada entrada o salida relacionada con su reloj.

**2. Página principal:** `@app.route('/')` consulta los relojes y calcula los totales. Flask pasa los resultados a la plantilla HTML `index.html`.

**3. Crear reloj:** `@app.post('/relojes')` comprueba los campos y crea una referencia nueva con stock 0. No permite referencias duplicadas.

**4. Entradas y salidas:** `@app.post('/movimientos')` valida cantidad, tipo y responsable. Una entrada suma existencias. Una salida resta solo si hay stock suficiente. El ajuste y el registro del movimiento se ejecutan como una única transacción para evitar información incoherente.

**5. Historial y CSV:** `/historial` muestra los 500 movimientos más recientes, con filtros. `/exportar.csv` descarga todos los movimientos en formato CSV con encabezados en español.

**6. Seguridad básica:** las consultas SQL utilizan parámetros, los formularios POST incluyen un token CSRF y las plantillas HTML escapan datos introducidos por usuarios. Esta protección NO sustituye un sistema de autenticación si se despliega públicamente.

## Cómo ejecutar las pruebas

Desde la raíz del proyecto, con el entorno activo:

```bash
python -m unittest discover -s tests -v
```

## Subir el código a GitHub

1. Crea un repositorio **vacío** en https://github.com/new, por ejemplo `control-relojes-python`, sin marcar la creación automática de README.
2. Abre una terminal en esta carpeta y ejecuta:

```bash
git init -b main
git add .
git commit -m "Proyecto inicial de inventario de relojes"
git remote add origin https://github.com/TU_USUARIO/control-relojes-python.git
git push -u origin main
```

Sustituye `TU_USUARIO` por tu nombre de usuario de GitHub. Necesitarás iniciar sesión / autenticarte si el sistema te lo solicita. El repositorio mostrará el código y el README, **no** la aplicación Flask ejecutándose: para que sea una web accesible en Internet es necesario desplegarla en un servidor compatible con Python.

## Ideas para una segunda versión

- Ventas con precio por transacción y facturación.
- Inicio de sesión con roles de administrador y vendedor.
- Proveedores/clientes, auditoría y copias de seguridad.
- Alertas configurables de stock mínimo por modelo.

**Nota:** el valor de inventario se calcula como `stock × precio unitario`; no representa beneficios ni facturación.
