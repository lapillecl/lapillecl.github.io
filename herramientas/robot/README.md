# Robot de La Pillé

Programa que corre en el computador de Lucas y hace sin Claude (cero tokens) el trabajo repetitivo de la pasada diaria.

- **Parte 1 (lista):** `robot.py` revisa stock, tallas y precio de cada oferta directo en Falabella y Mercado Libre, saca lo agotado o lo que subió, actualiza lo que bajó, extiende lo que sigue igual, sube `ofertas.json` y manda un resumen por Telegram.
- Parte 2 (pendiente): búsqueda en Knasta, veredicto y puerta automática.
- Parte 3 (pendiente): links de Creators F, publicación de nuevas e imágenes para historias.

## Instalación (una vez, ~15 minutos)

1. En PowerShell:
   ```
   mkdir $HOME\lapille-robot
   cd $HOME\lapille-robot
   iwr https://raw.githubusercontent.com/lapillecl/lapillecl.github.io/main/herramientas/robot/robot.py -OutFile robot.py
   ```
2. Token de GitHub: github.com → foto → Settings → Developer settings → Personal access tokens → **Fine-grained tokens** → Generate new token.
   - Resource owner: **lapillecl**. Repository access: **Only select repositories** → `lapillecl.github.io`.
   - Permissions → Repository permissions → **Contents: Read and write**. Expiración: 1 año.
3. `py robot.py --configurar` y pegar los dos tokens cuando los pida (no se ven al pegarlos; se guardan en robot.env, que nunca se sube a ningún lado).
   ```
   GITHUB_TOKEN=github_pat_...
   TELEGRAM_BOT_TOKEN=123456:ABC...
   ```
   El token del bot está en Telegram → @BotFather → /mybots → el bot de La Pillé → API Token.
4. En Telegram, escribirle **/start** al bot de La Pillé (para que pueda mandarte el resumen por privado).
5. Probar sin subir nada: `py robot.py --prueba`
6. Si se ve bien, la primera vez de verdad: `py robot.py`
7. Programarlo todos los días a las 20:00:
   ```
   schtasks /create /tn "LaPilleRobot" /sc daily /st 20:00 /tr "cmd /c cd /d C:\Users\Lucas\lapille-robot && py robot.py >> robot.log 2>&1"
   ```

Para actualizar el robot cuando Claude lo mejore: repetir el comando `iwr` del paso 1.
