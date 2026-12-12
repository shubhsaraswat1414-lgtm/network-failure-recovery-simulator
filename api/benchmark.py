from web_server import APIHandler


class handler(APIHandler):
    def do_GET(self):
        self.handle_benchmark()
