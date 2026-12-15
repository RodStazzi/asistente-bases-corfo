import os
import tempfile

# Base de datos temporal y sin modelo: los tests no usan red ni claves reales.
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["GEMINI_API_KEY"] = ""  # vacío: el .env local no la reemplaza
os.environ["APP_API_KEY"] = "clave-de-prueba"
os.environ["CONSULTAS_POR_MINUTO"] = "1000"
