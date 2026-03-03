from flask import Flask, request, send_file, render_template_string, redirect
import qrcode
import io
import sqlite3
from datetime import datetime
import webbrowser

app = Flask(__name__)

# ---------------- DATABASE ----------------
def init_db():
    conn = sqlite3.connect("qr_database.db")
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS qr_codes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            url TEXT,
            created_at TEXT
        )
    """)
    conn.commit()
    conn.close()

init_db()

# ---------------- HTML TEMPLATE ----------------
HTML = """
<!DOCTYPE html>
<html>
<head>
<title>QR Space Dashboard</title>

<style>
body {
    margin:0;
    overflow-x:hidden;
    background:black;
    font-family:Arial;
    color:white;
}

canvas {
    position:fixed;
    top:0;
    left:0;
    z-index:-1;
}

.nav {
    display:flex;
    justify-content:center;
    gap:30px;
    padding:20px;
    background:rgba(0,0,0,0.7);
}

.nav button {
    padding:10px 20px;
    cursor:pointer;
    border-radius:6px;
    border:none;
}

.section {
    display:none;
    padding:40px;
    text-align:center;
}

.card {
    background:rgba(0,0,0,0.7);
    padding:15px;
    margin:15px auto;
    width:350px;
    border-radius:10px;
}

input { padding:8px; margin:5px; }
a { color:white; text-decoration:none; }
</style>

<script>
function showSection(id){
    document.getElementById("generate").style.display="none";
    document.getElementById("history").style.display="none";
    document.getElementById(id).style.display="block";
}
</script>

</head>

<body>

<canvas id="stars"></canvas>

<div class="nav">
    <button onclick="showSection('generate')">Generate QR</button>
    <button onclick="showSection('history')">History</button>
</div>

<div id="generate" class="section" style="display:block;">
    <h2>Generate QR Code</h2>
    <form method="POST">
        <input name="name" placeholder="QR Name" required><br>
        <input name="url" placeholder="Enter URL" required><br>
        <button type="submit">Generate</button>
    </form>
</div>

<div id="history" class="section">
    <h2>QR History</h2>

    <form method="GET">
        <input name="search" placeholder="Search by name">
        <button type="submit">Search</button>
    </form>

    {% for qr in data %}
    <div class="card">
        <b>Name:</b> {{ qr[1] }}<br>
        <b>URL:</b> {{ qr[2] }}<br>
        <b>Created:</b> {{ qr[3] }}<br><br>

        <img src="/qr/{{ qr[0] }}" width="150"><br><br>

        <a href="/download/{{ qr[0] }}">Download</a> |
        <a href="/edit/{{ qr[0] }}">Edit</a> |
        <a href="/delete/{{ qr[0] }}">Delete</a>
    </div>
    {% endfor %}
</div>

<!-- 3D STAR BACKGROUND SCRIPT -->
<script>
const canvas = document.getElementById("stars");
const ctx = canvas.getContext("2d");

canvas.width = window.innerWidth;
canvas.height = window.innerHeight;

let stars = [];
let numStars = 800;

for(let i=0; i<numStars; i++){
    stars.push({
        x: (Math.random() - 0.5) * canvas.width,
        y: (Math.random() - 0.5) * canvas.height,
        z: Math.random() * canvas.width
    });
}

function animate(){
    ctx.fillStyle = "black";
    ctx.fillRect(0,0,canvas.width,canvas.height);

    for(let i=0; i<numStars; i++){
        let star = stars[i];
        star.z -= 2;

        if(star.z <= 0){
            star.z = canvas.width;
        }

        let k = 128.0 / star.z;
        let px = star.x * k + canvas.width/2;
        let py = star.y * k + canvas.height/2;

        if(px >= 0 && px <= canvas.width && py >= 0 && py <= canvas.height){
            let size = (1 - star.z/canvas.width) * 3;
            ctx.fillStyle = "white";
            ctx.fillRect(px, py, size, size);
        }
    }

    requestAnimationFrame(animate);
}

animate();
</script>

</body>
</html>
"""

# ---------------- HOME ----------------
@app.route("/", methods=["GET", "POST"])
def home():
    conn = sqlite3.connect("qr_database.db")
    c = conn.cursor()

    if request.method == "POST":
        name = request.form.get("name")
        url = request.form.get("url")

        if name and url:
            c.execute("INSERT INTO qr_codes (name, url, created_at) VALUES (?, ?, ?)",
                      (name, url, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            conn.commit()

    search = request.args.get("search")
    if search:
        c.execute("SELECT * FROM qr_codes WHERE name LIKE ?", ('%' + search + '%',))
    else:
        c.execute("SELECT * FROM qr_codes ORDER BY id DESC")

    data = c.fetchall()
    conn.close()

    return render_template_string(HTML, data=data)

# ---------------- SHOW QR ----------------
@app.route("/qr/<int:id>")
def show_qr(id):
    conn = sqlite3.connect("qr_database.db")
    c = conn.cursor()
    c.execute("SELECT url FROM qr_codes WHERE id=?", (id,))
    result = c.fetchone()
    conn.close()

    if result:
        img = qrcode.make(result[0])
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        buffer.seek(0)
        return send_file(buffer, mimetype="image/png")
    return ""

# ---------------- DOWNLOAD ----------------
@app.route("/download/<int:id>")
def download_qr(id):
    conn = sqlite3.connect("qr_database.db")
    c = conn.cursor()
    c.execute("SELECT name, url FROM qr_codes WHERE id=?", (id,))
    result = c.fetchone()
    conn.close()

    if result:
        img = qrcode.make(result[1])
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        buffer.seek(0)
        return send_file(
            buffer,
            mimetype="image/png",
            as_attachment=True,
            download_name=result[0] + ".png"
        )
    return ""

# ---------------- DELETE ----------------
@app.route("/delete/<int:id>")
def delete_qr(id):
    conn = sqlite3.connect("qr_database.db")
    c = conn.cursor()
    c.execute("DELETE FROM qr_codes WHERE id=?", (id,))
    conn.commit()
    conn.close()
    return redirect("/")

# ---------------- EDIT ----------------
@app.route("/edit/<int:id>", methods=["GET", "POST"])
def edit_qr(id):
    conn = sqlite3.connect("qr_database.db")
    c = conn.cursor()

    if request.method == "POST":
        new_name = request.form.get("name")
        c.execute("UPDATE qr_codes SET name=? WHERE id=?", (new_name, id))
        conn.commit()
        conn.close()
        return redirect("/")

    c.execute("SELECT name FROM qr_codes WHERE id=?", (id,))
    result = c.fetchone()
    conn.close()

    return f"""
    <body style='background:black;color:white;text-align:center;padding:50px;'>
    <h2>Edit QR Name</h2>
    <form method="POST">
        <input name="name" value="{result[0]}" required>
        <button type="submit">Update</button>
    </form>
    <br><a href="/">Back</a>
    </body>
    """

if __name__ == "__main__":
    webbrowser.open("http://127.0.0.1:5000")
    app.run(debug=True)