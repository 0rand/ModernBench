import json
from flask import Flask, render_template, jsonify, send_from_directory
from database import init_db, list_runs, get_run, get_results, get_scores_for_dashboard


def create_app():
    app = Flask(__name__, template_folder="templates", static_folder="static")

    @app.route("/")
    def index():
        conn = init_db()
        runs = list_runs(conn)
        runs_data = [dict(r) for r in runs]
        conn.close()
        return render_template("index.html", runs=runs_data)

    @app.route("/api/runs")
    def api_runs():
        conn = init_db()
        runs = list_runs(conn)
        conn.close()
        return jsonify([dict(r) for r in runs])

    @app.route("/api/results/<int:run_id>")
    def api_results(run_id):
        conn = init_db()
        run = get_run(conn, run_id)
        if not run:
            conn.close()
            return jsonify({"error": "Run not found"}), 404
        results = get_results(conn, run_id)
        conn.close()
        output = []
        for r in results:
            d = dict(r)
            if isinstance(d.get("inter_token_delays"), str):
                try:
                    d["inter_token_delays"] = json.loads(d["inter_token_delays"])
                except json.JSONDecodeError:
                    d["inter_token_delays"] = []
            output.append(d)
        return jsonify({"run": dict(run), "results": output})

    @app.route("/api/scores/<int:run_id>")
    def api_scores(run_id):
        conn = init_db()
        scores = get_scores_for_dashboard(conn, run_id)
        conn.close()
        return jsonify(scores)

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(host="0.0.0.0", port=8080, debug=True)
