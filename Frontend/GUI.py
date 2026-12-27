import os
import sys
from typing import Optional

from dotenv import dotenv_values
from PyQt6.QtCore import QSize, Qt, QTimer
from PyQt6.QtGui import (
    QColor,
    QFont,
    QIcon,
    QMovie,
    QPixmap,
    QTextCharFormat,
)
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

env_vars = dotenv_values(".env")
Assistantname = (env_vars.get("Assistantname") or "subbu").strip()
current_dir = os.getcwd()
TempDirPath = os.path.join(current_dir, "Frontend", "Files")
GraphicsDirPath = os.path.join(current_dir, "Frontend", "Graphics")

os.makedirs(TempDirPath, exist_ok=True)
os.makedirs(GraphicsDirPath, exist_ok=True)

old_chat_message = ""
_app_ref: Optional[QApplication] = None
_window_ref: Optional["MainWindow"] = None


def _screen_geometry():
    screen = QApplication.primaryScreen()
    if screen is not None:
        return screen.geometry()
    return QApplication.screens()[0].geometry()


def AnswerModifier(Answer: str) -> str:
    lines = Answer.split("\n")
    non_empty_lines = [line.strip() for line in lines if line.strip()]
    return "\n".join(non_empty_lines)


def QueryModifier(Query: str) -> str:
    new_query = Query.lower().strip()
    query_words = new_query.split()
    question_words = (
        "how", "what", "who", "where", "when", "why", "which",
        "whose", "whom", "can", "what's", "where's", "how's",
    )

    if any(new_query.startswith(word + " ") for word in question_words):
        if query_words and query_words[-1][-1] in [".", "?", "!"]:
            new_query = new_query[:-1] + "?"
        else:
            new_query += "?"
    else:
        if query_words and query_words[-1][-1] in [".", "?", "!"]:
            new_query = new_query[:-1] + "."
        else:
            new_query += "."

    return new_query.capitalize()


def TempDirectoryPath(Filename: str) -> str:
    return os.path.join(TempDirPath, Filename)


def GraphicsDirectoryPath(Filename: str) -> str:
    return os.path.join(GraphicsDirPath, Filename)


def SetMicrophoneStatus(Command: str) -> None:
    os.makedirs(TempDirPath, exist_ok=True)
    with open(TempDirectoryPath("Mic.data"), "w", encoding="utf-8") as file:
        file.write(Command)


def GetMicrophoneStatus() -> str:
    path = TempDirectoryPath("Mic.data")
    if not os.path.exists(path):
        SetMicrophoneStatus("False")
        return "False"
    try:
        with open(path, "r", encoding="utf-8") as file:
            return file.read().strip() or "False"
    except (OSError, PermissionError):
        return "False"


def SetAssistantStatus(Status: str) -> None:
    os.makedirs(TempDirPath, exist_ok=True)
    with open(TempDirectoryPath("Status.data"), "w", encoding="utf-8") as file:
        file.write(Status)


def GetAssistantStatus() -> str:
    path = TempDirectoryPath("Status.data")
    if not os.path.exists(path):
        SetAssistantStatus("Ready")
        return "Ready"
    try:
        with open(path, "r", encoding="utf-8") as file:
            return file.read().strip() or "Ready"
    except (OSError, PermissionError):
        return "Ready"


def ShowTextToScreen(Text: str) -> None:
    os.makedirs(TempDirPath, exist_ok=True)
    with open(TempDirectoryPath("Responses.data"), "w", encoding="utf-8") as file:
        file.write(Text)


def _load_icon_or_empty(filename: str, size: Optional[QSize] = None) -> QIcon:
    path = GraphicsDirectoryPath(filename)
    if os.path.exists(path):
        icon = QIcon(path)
        if size:
            return QIcon(icon.pixmap(size))
        return icon
    return QIcon()


def _attach_gif_movie(
    label: QLabel,
    gif_path: str,
    size: QSize,
    fallback_text: str,
    fallback_style: str,
) -> Optional[QMovie]:
    if not os.path.exists(gif_path):
        label.setText(fallback_text)
        label.setStyleSheet(fallback_style)
        return None

    movie = QMovie(gif_path)
    movie.setCacheMode(QMovie.CacheMode.CacheAll)
    movie.setScaledSize(size)

    if not movie.isValid():
        label.setText(fallback_text)
        label.setStyleSheet(fallback_style)
        return None

    label.setMovie(movie)

    def _sync_pixmap(_frame: int = 0) -> None:
        pixmap = movie.currentPixmap()
        if not pixmap.isNull():
            label.setPixmap(pixmap)

    movie.frameChanged.connect(_sync_pixmap)
    movie.start()
    _sync_pixmap(0)
    QTimer.singleShot(120, lambda: _sync_pixmap(0))
    return movie


class ChatSection(QWidget):
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)

        self.chat_text_edit = QTextEdit()
        self.chat_text_edit.setReadOnly(True)
        self.chat_text_edit.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        self.chat_text_edit.setFrameStyle(QFrame.Shape.NoFrame)
        self.chat_text_edit.setStyleSheet("background-color: black; color: white;")
        self.chat_text_edit.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )

        font = QFont()
        font.setPointSize(13)
        self.chat_text_edit.setFont(font)
        layout.addWidget(self.chat_text_edit)

        self.gif_label = QLabel()
        self.gif_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.gif_label.setStyleSheet("background-color: black; border: none;")
        self.movie = _attach_gif_movie(
            label=self.gif_label,
            gif_path=GraphicsDirectoryPath("Jarvis.gif"),
            size=QSize(480, 270),
            fallback_text=f"{Assistantname} Active",
            fallback_style="color: #9aa0a6; font-size: 16px;",
        )
        layout.addWidget(self.gif_label)

        self.label = QLabel("")
        self.label.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.label.setStyleSheet(
            "color: white; font-size: 16px; margin-right: 20px; border: none;"
        )
        layout.addWidget(self.label)

        self.setStyleSheet("background-color: black;")

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.loadMessages)
        self.timer.timeout.connect(self.SpeechRecogText)
        self.timer.start(200)

    def loadMessages(self) -> None:
        global old_chat_message
        path = TempDirectoryPath("Responses.data")
        if not os.path.exists(path):
            return
        try:
            with open(path, "r", encoding="utf-8") as file:
                messages = file.read()
        except (OSError, PermissionError):
            return

        if messages and messages != old_chat_message:
            self.addMessage(message=messages, color="White")
            old_chat_message = messages

    def SpeechRecogText(self) -> None:
        path = TempDirectoryPath("Status.data")
        if not os.path.exists(path):
            return
        try:
            with open(path, "r", encoding="utf-8") as file:
                messages = file.read().strip()
        except (OSError, PermissionError):
            return
        self.label.setText(messages)

    def addMessage(self, message: str, color: str) -> None:
        cursor = self.chat_text_edit.textCursor()
        char_format = QTextCharFormat()
        char_format.setForeground(QColor(color))
        cursor.setCharFormat(char_format)
        cursor.insertText(message + "\n\n")
        self.chat_text_edit.setTextCursor(cursor)
        self.chat_text_edit.verticalScrollBar().setValue(
            self.chat_text_edit.verticalScrollBar().maximum()
        )


class InitialScreen(QWidget):
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        geom = _screen_geometry()
        screen_width = geom.width()
        screen_height = geom.height()

        content_layout = QVBoxLayout(self)
        content_layout.setContentsMargins(0, 20, 0, 40)
        content_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        target_w = max(min(screen_width - 120, 720), 320)
        target_h = max(min(screen_height - 260, 405), 180)

        self.gif_label = QLabel()
        self.gif_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.gif_label.setStyleSheet("background-color: black; border: none;")
        self.movie = _attach_gif_movie(
            label=self.gif_label,
            gif_path=GraphicsDirectoryPath("Jarvis.gif"),
            size=QSize(target_w, target_h),
            fallback_text=f"{Assistantname} Ready",
            fallback_style="color: white; font-size: 28px;",
        )

        self.icon_label = QLabel()
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.icon_label.setCursor(Qt.CursorShape.PointingHandCursor)

        self.toggled = False
        SetMicrophoneStatus("False")
        self.load_icon(GraphicsDirectoryPath("Mic_off.png"), 60, 60)
        self.icon_label.mousePressEvent = self.toggle_icon

        self.label = QLabel("")
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setStyleSheet("color: white; font-size: 16px; margin-bottom: 10px;")

        content_layout.addWidget(self.gif_label)
        content_layout.addWidget(self.label)
        content_layout.addWidget(self.icon_label)

        self.setStyleSheet("background-color: black;")
        self.setFixedSize(screen_width, screen_height)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.SpeechRecogText)
        self.timer.start(200)

    def load_icon(self, path: str, width: int, height: int) -> None:
        if os.path.exists(path):
            pixmap = QPixmap(path)
            new_pixmap = pixmap.scaled(
                width,
                height,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            self.icon_label.setPixmap(new_pixmap)
        else:
            self.icon_label.setText("MIC ON" if self.toggled else "MIC OFF")
            self.icon_label.setStyleSheet("color: white; font-size: 16px; padding: 12px;")

    def SpeechRecogText(self) -> None:
        path = TempDirectoryPath("Status.data")
        if not os.path.exists(path):
            return
        try:
            with open(path, "r", encoding="utf-8") as file:
                text = file.read().strip()
        except (OSError, PermissionError):
            return
        self.label.setText(text)

    def toggle_icon(self, event=None) -> None:
        if not self.toggled:
            self.load_icon(GraphicsDirectoryPath("Mic_on.png"), 60, 60)
            SetMicrophoneStatus("True")
            self.toggled = True
        else:
            self.load_icon(GraphicsDirectoryPath("Mic_off.png"), 60, 60)
            SetMicrophoneStatus("False")
            self.toggled = False


class MessageScreen(QWidget):
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        geom = _screen_geometry()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.chat_section = ChatSection(self)
        layout.addWidget(self.chat_section)

        self.setStyleSheet("background-color: black;")
        self.setFixedSize(geom.width(), geom.height())


class CustomTopBar(QWidget):
    def __init__(self, parent: QWidget, stacked_widget: QStackedWidget):
        super().__init__(parent)
        self.stacked_widget = stacked_widget
        self.initUI()

    def initUI(self) -> None:
        self.setFixedHeight(50)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 0, 10, 0)
        layout.setAlignment(Qt.AlignmentFlag.AlignRight)

        home_button = QPushButton("  Home")
        home_button.setIcon(_load_icon_or_empty("Home.png"))
        home_button.setStyleSheet("height:40px; background-color:white; color:black; padding:0 12px;")

        message_button = QPushButton("  Chat")
        message_button.setIcon(_load_icon_or_empty("Chats.png"))
        message_button.setStyleSheet("height:40px; background-color:white; color:black; padding:0 12px;")

        minimize_button = QPushButton()
        minimize_button.setIcon(_load_icon_or_empty("Minimize.png"))
        minimize_button.setStyleSheet("background-color:white; width:40px; height:40px;")
        minimize_button.clicked.connect(self.minimizeWindow)

        self.maximize_button = QPushButton()
        self.maximize_icon = _load_icon_or_empty("Maximize.png")
        self.restore_icon = _load_icon_or_empty("Minimize.png")
        self.maximize_button.setIcon(self.maximize_icon)
        self.maximize_button.setStyleSheet("background-color:white; width:40px; height:40px;")
        self.maximize_button.clicked.connect(self.maximizeWindow)

        close_button = QPushButton()
        close_button.setIcon(_load_icon_or_empty("Close.png"))
        close_button.setStyleSheet("background-color:white; width:40px; height:40px;")
        close_button.clicked.connect(self.closeWindow)

        title_label = QLabel(f" {Assistantname.capitalize()} AI  ")
        title_label.setStyleSheet("color: black; font-size: 18px; background-color: white;")

        layout.addWidget(title_label)
        layout.addStretch(1)
        layout.addWidget(home_button)
        layout.addWidget(message_button)
        layout.addStretch(1)
        layout.addWidget(minimize_button)
        layout.addWidget(self.maximize_button)
        layout.addWidget(close_button)

        home_button.clicked.connect(lambda: self.stacked_widget.setCurrentIndex(0))
        message_button.clicked.connect(lambda: self.stacked_widget.setCurrentIndex(1))

        self.setStyleSheet("background-color: white;")

    def minimizeWindow(self) -> None:
        win = self.window()
        if win is not None:
            win.showMinimized()

    def maximizeWindow(self) -> None:
        win = self.window()
        if win is None:
            return
        if win.isMaximized():
            win.showNormal()
            self.maximize_button.setIcon(self.maximize_icon)
        else:
            win.showMaximized()
            self.maximize_button.setIcon(self.restore_icon)

    def closeWindow(self) -> None:
        win = self.window()
        if win is not None:
            win.close()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self.stacked_widget: Optional[QStackedWidget] = None
        self.top_bar: Optional[CustomTopBar] = None
        self.initUI()

    def initUI(self) -> None:
        geom = _screen_geometry()
        screen_width = geom.width()
        screen_height = geom.height()

        self.stacked_widget = QStackedWidget(self)
        self.stacked_widget.addWidget(InitialScreen(self))
        self.stacked_widget.addWidget(MessageScreen(self))

        self.setGeometry(0, 0, screen_width, screen_height)
        self.setStyleSheet("background-color: black;")

        self.top_bar = CustomTopBar(self, self.stacked_widget)
        self.setMenuWidget(self.top_bar)
        self.setCentralWidget(self.stacked_widget)


def GraphicalUserInterface() -> None:
    global _app_ref, _window_ref
    _app_ref = QApplication.instance() or QApplication(sys.argv)
    _window_ref = MainWindow()
    _window_ref.show()
    code = _app_ref.exec()
    print(f"QT_EXIT_CODE: {code}", flush=True)


if __name__ == "__main__":
    GraphicalUserInterface()