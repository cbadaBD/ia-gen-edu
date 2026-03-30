# 🔐 Flujo de Inicio de Sesión (Login Flow) — IA-GEN-EDU

Este documento explica cómo funciona el proceso de autenticación en la plataforma, desde el frontend hasta la base de datos.

---

## 1. Arquitectura de Autenticación
El sistema utiliza una arquitectura **Decoupled** (desacoplada):
- **Frontend (React)**: Maneja la interfaz de usuario y el almacenamiento del token.
- **Backend (FastAPI)**: Valida credenciales, genera tokens JWT y protege los endpoints.
- **Base de Datos (SQLite)**: Almacena usuarios con contraseñas encriptadas mediante `bcrypt`.

---

## 2. Proceso Paso a Paso (Frontend)

### 2.1 Componente `Login.jsx`
El usuario interactúa con el formulario en `frontend/src/pages/Login.jsx`. Al presionar "Ingresar":

1.  Se captura el `email` y la `password`.
2.  Se envía una petición `POST` a `/api/auth/login`.
3.  **Respuesta Exitosa**:
    - Se recibe un `access_token` (JWT).
    - Se guarda en `localStorage.setItem('token', token)`.
    - Se actualiza el estado global (`setUser`) y se redirige al Dashboard (`/`).
4.  **Error**: Se muestra el mensaje enviado por el backend (ej: "Invalid Credentials").

---

## 3. Proceso de Validación (Backend)

### 3.1 Ruta de Login (`src/api/routes/auth.py`)
Cuando el backend recibe la petición:
1.  Busca al usuario en la tabla `users` por su email.
2.  Si existe, utiliza `auth_utils.verify_password`.

### 3.2 Seguridad de Contraseñas (`src/api/auth_utils.py`)
Utilizamos **Passlib** con el algoritmo **Bcrypt** para la seguridad.
- **Hasheo en Registro**: Las contraseñas NUNCA se guardan en texto plano. Se genera un "hash" único e irreversible.
- **Verificación en Login**: Se compara la contraseña ingresada con el hash guardado.
    - *Nota técnica:* Recientemente se ajustó la versión de `bcrypt` a la `3.2.2` para asegurar compatibilidad con la versión instalada de Python y Passlib.

### 3.3 Generación del Token JWT
Si la contraseña es correcta, el sistema genera un **JSON Web Token (JWT)**:
- **Payload**: Contiene el `sub` (email del usuario) y la fecha de expiración (`exp`).
- **Firma**: Se firma con una `SECRET_KEY` privada del servidor para que nadie pueda falsificarlo.

---

## 4. Persistencia y Seguridad (App.jsx)
En cada carga de la página, `App.jsx` verifica si existe un token en el almacenamiento local:
```javascript
const token = localStorage.getItem('token')
if (token) {
  setUser({ token }) // El usuario se mantiene logueado
}
```

---

## 5. Resumen del Flujo de Datos
```mermaid
sequenceDiagram
    participant U as Usuario (Browser)
    participant F as Frontend (React)
    participant B as Backend (FastAPI)
    participant DB as Base de Datos (SQLite)

    U->>F: Ingresa Email y Password
    F->>B: POST /auth/login {email, pass}
    B->>DB: Consultar usuario por Email
    DB-->>B: Retorna Hash de Password
    B->>B: bcrypt.verify(pass, hash)
    B-->>F: Retorna {access_token: "JWT..."}
    F->>F: Guardar token en localStorage
    F->>U: Redirigir a Dashboard
```
---
