from pathlib import Path

from flask import Flask, abort, render_template

app = Flask(__name__)


@app.route("/")
def root():
    return render_template("root.html")


@app.route("/p<int:page_id>")
def document(page_id: int):
    """Serve a numbered HTML document from the templates directory."""
    template_name = f"p{page_id}.html"
    template_path = Path(app.root_path) / app.template_folder / template_name

    if not template_path.is_file():
        abort(404)

    return render_template(template_name)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8000, debug=True)
