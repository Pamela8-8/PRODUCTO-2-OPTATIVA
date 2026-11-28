import os
import uvicorn

if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)))   # funciona aunque lo abras desde otra carpeta
    print("\n  Gestor de Tareas -> abre http://127.0.0.1:8001  en tu navegador\n")
    uvicorn.run("main:app", host="127.0.0.1", port=8001, reload=True)
