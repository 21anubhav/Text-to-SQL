# health_check_server.py
from http.server import BaseHTTPRequestHandler, HTTPServer
import os

class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-type", "text/plain")
        self.end_headers()
        self.wfile.write(b"OK")
    
    def log_message(self, format, *args):
        # Suppress log messages to keep the container log clean
        return

if __name__ == "__main__":
    # Use the port specified by the PORT env var, default to 8000
    port = int(os.environ.get('PORT', 8000))
    server_address = ('0.0.0.0', port)
    httpd = HTTPServer(server_address, HealthCheckHandler)
    print(f"Starting simple health check server on port {port}...")
    httpd.serve_forever()