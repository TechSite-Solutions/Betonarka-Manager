"""Místní spuštění aplikace Betonárka na adrese http://127.0.0.1:8765/."""
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from threading import Timer
import webbrowser

PORT = 8765


def main():
    folder = Path(__file__).resolve().parent
    handler = partial(SimpleHTTPRequestHandler, directory=str(folder))
    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), handler)
    except OSError as exc:
        print(f"Nepodařilo se spustit místní server na portu {PORT}: {exc}")
        print("Aplikace již možná běží. Zkontrolujte http://127.0.0.1:8765/")
        return
    url = f"http://127.0.0.1:{PORT}/"
    print("Betonárka — týdenní plán")
    print("Otevřete", url)
    print("Server ukončíte klávesami Ctrl+C nebo zavřením tohoto okna.")
    Timer(0.7, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
