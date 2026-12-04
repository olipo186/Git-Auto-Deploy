import unittest

class WebhookTestCaseBase(unittest.TestCase):

    thread = None

    def setUp(self):
        import sys

        # Use our custom importer to replace certain modules with stub modules to
        # enable testing of other parts of GAD
        if not any(isinstance(f, StubImporter) for f in sys.meta_path):
            sys.meta_path.insert(0, StubImporter())

    def start_gad(self, test_config):
        import sys
        import time
        import os

        # Add repo root to sys path
        repo_root = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), '..'))
        sys.path.insert(1, repo_root)

        from gitautodeploy.cli.config import get_config_defaults, init_config

        config = get_config_defaults()
        config.update(test_config)

        init_config(config)

        # Create a GAD instance
        self.thread = GADRunnerThread(config)

        # Run GAD in a thread
        self.thread.start()

    def gad_port(self):
        return self.thread.port

    def await_gad(self):
        """Waits for GAD and all it's threads to complete."""
        import threading

        # Wait for GAD runner thread to finish
        self.thread.join()

        # Wait for all request handler threads to finish
        main_thread = threading.current_thread()
        for current_thread in threading.enumerate():
            if current_thread == main_thread:
                continue
            # print "Waiting for thread %s to finish" % current_thread
            current_thread.join()

    def tearDown(self):
        pass


class StubImporter(object):
    """Meta path finder that replaces certain gitautodeploy modules with test stubs."""

    overload_modules = ['gitautodeploy.wrappers.git', 'gitautodeploy.wrappers.process']

    @staticmethod
    def _stub_path(full_name):
        import os
        repo_root = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), '..'))
        return os.path.join(repo_root, 'test', 'stubs', full_name.split('.')[-1] + '.py')

    # Python 3.4+
    def find_spec(self, full_name, path=None, target=None):
        if full_name not in self.overload_modules:
            return None
        import importlib.util
        return importlib.util.spec_from_file_location(full_name, self._stub_path(full_name))

    # Python 2 (find_module/load_module were removed in Python 3.12)
    def find_module(self, full_name, package_path=None):
        if full_name in self.overload_modules:
            return self
        return None

    def load_module(self, full_name):
        import imp
        import sys
        module = imp.load_source(full_name, self._stub_path(full_name))
        sys.modules[full_name] = module
        return module


import threading

class GADRunnerThread(threading.Thread):
    def __init__(self, config):
        super(GADRunnerThread, self).__init__()
        import sys
        import time

        from gitautodeploy import GitAutoDeploy

        self._app = GitAutoDeploy()
        self._app.setup(config)

        # Setup HTTP server, but do not start serving
        self._app.serve_http(serve_forever=False)

        # Store PID and port in thread instance
        self.pid = self._app._pid
        self.port = self._app._http_port

    def run(self):
        self._app._http_server.handle_request()

    def exit(self):
        self._app.stop()
        self._app.close()
