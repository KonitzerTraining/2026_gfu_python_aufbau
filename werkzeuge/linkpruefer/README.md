# linkpruefer

Kleines Kommandozeilenwerkzeug: liest URLs aus einer Datei (eine je Zeile) oder von der
Kommandozeile und meldet für jede den HTTP-Statuscode.

Steht hier stellvertretend für ein OSINT-Werkzeug, wie man es auf GitHub findet –
→ Handbuch 2.5 „Ein Werkzeug von GitHub installieren und anpassen“.

```bash
pip install -e werkzeuge/linkpruefer      # aus dem Kursprojekt, editierbar
# bei einem echten Projekt auf GitHub z. B.:
# pip install "git+https://github.com/<besitzer>/<projekt>.git"
# uv tool install "git+https://github.com/<besitzer>/<projekt>.git"

linkpruefer http://127.0.0.1:8000/ http://127.0.0.1:8000/gibtsnicht
linkpruefer --datei links.txt
```
