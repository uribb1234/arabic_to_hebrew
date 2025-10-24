#!/bin/bash
set -e

# --- הגדרות בסיסיות ---
PROJECT_DIR="$HOME/Desktop/Programming/Arabic"
VENV_DIR="$PROJECT_DIR/venv"

echo "📂 יוצר סביבה ב: $VENV_DIR"
mkdir -p "$PROJECT_DIR"
cd "$PROJECT_DIR"

# --- יצירת סביבה וירטואלית ---
if [ ! -d "$VENV_DIR" ]; then
    python3 -m venv venv
    echo "✅ סביבה וירטואלית נוצרה"
else
    echo "⚙️  סביבה כבר קיימת"
fi

# --- הפעלת הסביבה ---
source "$VENV_DIR/bin/activate"

# --- עדכון pip ---
pip install --upgrade pip

# --- התקנת ספריות נדרשות ---
echo "📦 מתקין whisper, googletrans ו-ffmpeg-python"
pip install git+https://github.com/openai/whisper.git googletrans==4.0.0-rc1 ffmpeg-python

# --- בדיקת התקנה ---
echo "🧠 בדיקת whisper..."
python -c "import whisper; print('Whisper version:', whisper.__version__)"

echo "✅ הכל מוכן! כדי להפעיל את הסביבה:"
echo "source $VENV_DIR/bin/activate"

