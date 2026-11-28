import os
import uvicorn

if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)))   # funciona aunque lo abras desde otra carpeta
    print("\n  Control de Inventario -> abre http://127.0.0.1:8002  en tu navegador\n")
    uvicorn.run("main:app", host="127.0.0.1", port=8002, reload=True)
