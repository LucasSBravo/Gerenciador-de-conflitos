Como Rodar e Gerar o Executável
🧩 1️⃣ Criar ambiente virtual (venv)
python -m venv venv

🧩 2️⃣ Ativar o ambiente virtual

Windows (PowerShell):

.\venv\Scripts\activate


Linux/Mac:

source venv/bin/activate

🧩 3️⃣ Instalar dependências
pip install -r requirements.txt

🧩 4️⃣ Executar o projeto no modo desenvolvimento
python backend/app.py


Após alguns segundos, o navegador abrirá automaticamente em:

http://127.0.0.1:5500

🧩 5️⃣ Gerar o executável (.exe) com PyInstaller

Antes de tudo, instale o PyInstaller:

pip install pyinstaller


Então, gere o executável:

pyinstaller --onefile --noconsole --add-data "frontend;frontend" backend/app.py


📁 O arquivo final será criado em:

dist/app.exe

🧩 6️⃣ Executar o projeto compilado

Basta clicar duas vezes em app.exe.
O backend Flask será iniciado e abrirá automaticamente o navegador exibindo o mapa interativo.

⚙️ Dica adicional

Se quiser testar logs ou erros durante o desenvolvimento, remova o parâmetro --noconsole:

pyinstaller --onefile --add-data "frontend;frontend" backend/app.py