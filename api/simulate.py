from web_server import APIHandler


class handler(APIHandler):
    def do_POST(self):
        self.handle_simulation()
