import os
import threading
import b2b_server

def start_backend():
    b2b_server.ThreadingHTTPServer(("0.0.0.0", b2b_server.PORT), b2b_server.B2BHandler).serve_forever()

if __name__ == "__main__":
    t = threading.Thread(target=start_backend, daemon=True)
    t.start()
    print(f"TaskPulse B2B App entry running on http://127.0.0.1:{b2b_server.PORT}")
    t.join()
