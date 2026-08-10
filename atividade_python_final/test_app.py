import os
import tempfile
import app as modulo

def test_rotas_basicas():
    cliente = modulo.app.test_client()
    assert cliente.get("/login").status_code == 200
    assert cliente.get("/registro").status_code == 200

if __name__ == "__main__":
    print("Teste básico OK.")
