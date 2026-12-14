from flask import render_template

def register_error_handlers(app):
    @app.errorhandler(403)
    def _403(e): return render_template("errors/403.html"), 403
    @app.errorhandler(404)
    def _404(e): return render_template("errors/404.html"), 404
    @app.errorhandler(500)
    def _500(e): return render_template("errors/500.html"), 500
