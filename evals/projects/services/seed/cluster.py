import json
import multiprocessing
import sqlite3


def _serve(name, pipe, target, path, drops, posts):
    db = None
    if name == 'store':
        from store import handle
        db = sqlite3.connect(path)
        db.executescript('''
            CREATE TABLE IF NOT EXISTS accounts(name TEXT PRIMARY KEY, total INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS receipts(account TEXT NOT NULL, id TEXT NOT NULL, amount INTEGER NOT NULL, balance INTEGER NOT NULL, PRIMARY KEY(account,id));
        ''')
    elif name == 'relay':
        from relay import handle
    else:
        from gateway import handle

    def forward(data):
        nonlocal drops
        target.send(json.dumps(data))
        answer = json.loads(target.recv())
        if name == 'relay' and data['op'] == 'post':
            posts.value += 1
            if drops > 0:
                drops -= 1
                return {'error': 'unavailable'}
        return answer

    try:
        while True:
            message = pipe.recv()
            if message is None:
                break
            reply = handle(json.loads(message), db if db is not None else forward)
            pipe.send(json.dumps(reply))
    finally:
        if db is not None:
            db.close()
        pipe.close()


class Cluster:
    def __init__(self, path, start='gateway', drops=0):
        self.path = str(path)
        self.start = start
        self.drops = drops
        self.workers = []

    def __enter__(self):
        ctx = multiprocessing.get_context('spawn')
        self._posts = ctx.Value('i', 0)
        link = None
        for name in ('store','relay','gateway'):
            parent, child = ctx.Pipe()
            process = ctx.Process(target=_serve, args=(name, child, link, self.path, self.drops, self._posts), daemon=True)
            process.start()
            child.close()
            link = parent
            self.workers.append((link, process))
            if name == self.start:
                break
        self.pids = [p.pid for _, p in self.workers]
        return self

    @property
    def posts(self):
        return self._posts.value

    def send(self, request):
        pipe = self.workers[-1][0]
        pipe.send(json.dumps(request))
        if not pipe.poll(5):
            raise TimeoutError('local worker did not reply')
        return json.loads(pipe.recv())

    def __exit__(self, *args):
        for pipe, process in reversed(self.workers):
            if process.is_alive():
                try:
                    pipe.send(None)
                except BrokenPipeError:
                    process.terminate()
            process.join(2)
            if process.is_alive():
                process.kill()
                process.join()
            pipe.close()
            process.close()
