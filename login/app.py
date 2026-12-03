#!/usr/bin/env python3

from flask import Flask, flash, redirect, render_template, request, session, url_for
from flask_mysqldb import MySQL
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)

app.config["TEMPLATES_AUTO_RELOAD"] = True
app.config["MYSQL_HOST"] = "localhost"
app.config["MYSQL_USER"] = "root"
app.config["MYSQL_PASSWORD"] = "SeMeOlvido01"
app.config["MYSQL_DB"] = "dbflask"
app.secret_key = "mysecretkey"

mysql = MySQL(app)

@app.route("/")
def home():
    return render_template("login.html")

# REGISTRO DE USUARIOS
@app.route("/registro", methods=["GET", "POST"])
def registro():
    if request.method == "POST":
        id_usuario = request.form.get("id_usuario")
        nombre = request.form["nombre"]
        apellido_p = request.form["apellido_p"]
        apellido_m = request.form["apellido_m"]
        correo = request.form["correo"]
        contraseña = request.form["contraseña"]
        id_rol = request.form.get("id_rol")
        if id_rol is None:
            id_rol = "2" # Usuario normal, no admin
        password_hash = generate_password_hash(contraseña) # generamos un hash a partir de la contraseña proporcionada por el usuario
        cursor = mysql.connection.cursor()
        if id_usuario == "" or id_usuario is None: # usuario nuevo, registrar
            print("Registrando usuario nuevo")
            sql = "select id_usuario from usuarios where correo = %s"
            cursor.execute(sql, (correo,))
            if cursor.fetchone():
                cursor.close()
                flash("Este usuario ya se encuentra registrado.")
                return redirect(url_for("login")) # si el usuario existe, ir al login
            sql = "insert into usuarios (nombre, apellido_p, apellido_m, correo, password_hash, id_rol) values (%s, %s, %s, %s, %s, %s)"
            cursor.execute(sql, (nombre, apellido_p, apellido_m, correo, password_hash, id_rol,))
            mysql.connection.commit()
            cursor.close()
            flash("Usuario registrado exitosamente.")
        else: # usuario ya registrado, editar
            print("Actualizar usuario existente")
            sql = "update usuarios set nombre=%s, apellido_p=%s, apellido_m=%s, correo=%s, password_hash=%s, id_rol=%s where id_usuario=%s"
            params = (nombre, apellido_p, apellido_m, correo, password_hash, id_rol, id_usuario)
            if id_rol == "2":
                # comprobar que haya más de un administrador
                cursor.execute("select count(*) from usuarios where id_rol=1")
                result = cursor.fetchone()
                if result[0] <= 1:
                    flash("Debe haber por lo menos un Administrador.")
                    return redirect(url_for("admin"))
            cursor.execute(sql, params)
            mysql.connection.commit()
            if cursor.rowcount > 0:
                flash("Los datos del usuario han sido cambiados.")
                if id_usuario == str(session["id_usuario"]) and id_rol == "2": # si soy yo mismo y me estoy degradando a usuario normal,
                    flash("Ya no eres Administrador")
                    return redirect(url_for("logout")) # cerrar sesión
            else:
                flash("No se pudo guardar los datos del usuario.")
            cursor.close()
            
        if session.get("rol") == "Administrador":
            return redirect(url_for("admin"))
        else:
            return redirect(url_for("home"))
    return render_template("registro.html")


# Eliminar usuarios
@app.route("/eliminar", methods=['GET'])
def eliminar():
    if request.method == 'GET':
        id_usuario = request.args["id"]
        if id_usuario == str(session["id_usuario"]):
            flash("No te puedes eliminar a ti mismo.")
            return redirect(url_for("admin"))
        if session.get("rol") != "Administrador":
            return "Acceso denegado.", 403
        cursor = mysql.connection.cursor()
        cursor.execute("delete from usuarios where id_usuario=%s", (id_usuario,))
        mysql.connection.commit()
        if cursor.rowcount > 0:
            flash("Usuario eliminado.")
        else:
            flash("No se eliminó ningún usuario.")
        cursor.close()
    return redirect(url_for("admin"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        correo = request.form["correo"]
        password = request.form["password"]
        cursor = mysql.connection.cursor()
        sql = "select u.id_usuario, u.nombre, u.apellido_p, u.apellido_m, u.correo, u.password_hash, r.nombre from usuarios as u inner join roles as r on u.id_rol = r.id_rol where u.correo = %s"
        cursor.execute(sql, (correo,))
        usuario = cursor.fetchone()
        cursor.close()
        if usuario and check_password_hash(usuario[5], password):
            session["id_usuario"] = usuario[0]
            session["nombre"] = usuario[1]
            session["rol"] = usuario[6]
            if session["rol"] == "Administrador": # si el usuario existe y es Administrador,
                return redirect(url_for("admin")) # abrir panel de Administrador
            return redirect(url_for("usuario")) # si existe pero no es Administrador, abrir panel de usuario
        # si no existe el usuario
        flash("Correo o contraseña incorrectos.")
        return render_template("login.html")
    return render_template("login.html")

@app.route("/usuario")
def usuario():
    if "id_usuario" not in session:
        flash("Usuario no autenticado.")
        return redirect(url_for("login"))
    if session["rol"] == "Usuario":
        cursor = mysql.connection.cursor()
        cursor.execute("select * from productos")
        productos = cursor.fetchall()
        cursor.close()
        return render_template("usuario.html", nombre=session["nombre"], listProductos=productos)
    return "Acceso denegado.", 403

@app.route("/admin")
def admin():

    if "id_usuario" not in session:
        flash("Usuario no autenticado.")
        return redirect(url_for("login"))

    if session.get("rol") != "Administrador":
        return "Acceso denegado", 403

    # CONSULTAR TODOS LOS USUARIOS
    con = mysql.connection.cursor()

    con.execute("""
        SELECT usuarios.id_usuario,
               usuarios.nombre,
               usuarios.apellido_p,
               usuarios.apellido_m,
               usuarios.correo,
               roles.nombre
        FROM usuarios
        INNER JOIN roles
        ON usuarios.id_rol = roles.id_rol
    """)

    conUsuarios = con.fetchall()
    con.close()

    return render_template(
        "administrador.html",
        nombre=session["nombre"],
        listUsers=conUsuarios,
    )

# Rutas para guardar lista de usuarios

@app.route("/guardarProducto", methods=["POST"])
def guardarProducto():
    if session.get("rol") != "Usuario":
        return "Acceso denegado.", 403
    if request.method == "POST":
        id_producto = request.form["id_producto"]
        nombre = request.form["nombre_producto"]
        descripcion = request.form["descripcion"]
        precio = request.form["precio"]
        if float(precio) < 1:
            flash("El precio debe ser mínimo 1.")
            return redirect(url_for("usuario"))
        stock = request.form["stock"]
        if int(stock) < 0:
            flash("El stock debe ser mínimo cero.")
            return redirect(url_for("usuario"))
        print(nombre, descripcion, precio, stock)
        cursor = mysql.connection.cursor()
        if id_producto == "" or id_producto is None: # producto nuevo, registrar
            print("Registrando producto nuevo")
            sql = "select id_producto from productos where nombre = %s"
            cursor.execute(sql, (nombre,))
            if cursor.fetchone():
                cursor.close()
                flash("Este producto ya se encuentra registrado.")
                return redirect(url_for("usuario")) # si el producto existe, regresar
            sql = "insert into productos (nombre, descripcion, precio, stock) values (%s, %s, %s, %s)"
            cursor.execute(sql, (nombre, descripcion, precio, stock,))
            mysql.connection.commit()
            cursor.close()
            flash("Producto registrado exitosamente.")
        else: # producto ya registrado, editar
            print("Actualizar producto existente")
            sql = "update productos set nombre=%s, descripcion=%s, precio=%s, stock=%s where id_producto=%s"
            params = (nombre, descripcion, precio, stock, id_producto)
            cursor.execute(sql, params)
            mysql.connection.commit()
            if cursor.rowcount > 0:
                flash("El producto fue actualizado.")
            else:
                flash("No se pudo guardar los datos del producto.")
            cursor.close()
        return redirect(url_for("usuario"))
    return "Error interno", 500

@app.route("/eliminarProducto", methods=['GET'])
def eliminarProducto():
    if session.get("rol") != "Usuario":
        return "Acceso denegado.", 403
    if request.method == 'GET':
        id_producto = request.args["id"]
        cursor = mysql.connection.cursor()
        cursor.execute("delete from productos where id_producto=%s", (id_producto,))
        mysql.connection.commit()
        if cursor.rowcount > 0:
            flash("Producto eliminado.")
        else:
            flash("No se eliminó ningún producto.")
        cursor.close()
    return redirect(url_for("usuario"))

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))

if __name__ == "__main__":
    app.run(port=5000, debug=True)
