"""Dialog: eigene Overpass-Server eintragen (Werkzeuge -> Overpass-Server...)."""

from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QSpinBox,
    QVBoxLayout,
)

from src.i18n import tr
from src.osm.overpass_client import OverpassClient
from src.osm.overpass_servers import (
    MAX_SERVERS,
    MAX_WORKERS,
    MIN_WORKERS,
    load_settings,
    parse_server_lines,
    save_settings,
)


class OverpassServerDialog(QDialog):

    def __init__(self, parent=None, path=None):

        super().__init__(parent)

        self._path = path
        settings = load_settings(path)

        self.setWindowTitle(tr("Overpass-Server"))
        self.setMinimumWidth(560)

        layout = QVBoxLayout(self)

        info = QLabel(
            tr("Eigene Overpass-Server (z. B. ein bezahlter Zugang) werden vor den "
            "freien Servern gefragt. Eine Adresse pro Zeile, vollständig mit "
            "https:// und /api/interpreter. Der Kachel-Cache bleibt erhalten.")
        )
        info.setWordWrap(True)
        layout.addWidget(info)

        self.servers_edit = QPlainTextEdit()
        self.servers_edit.setPlaceholderText("https://example.com/api/interpreter")
        self.servers_edit.setPlainText("\n".join(settings["servers"]))
        self.servers_edit.setFixedHeight(110)
        layout.addWidget(self.servers_edit)

        self.only_custom_checkbox = QCheckBox(tr("Nur eigene Server verwenden (freie Server nicht fragen)"))
        self.only_custom_checkbox.setChecked(settings["only_custom"])
        layout.addWidget(self.only_custom_checkbox)

        workers_row = QHBoxLayout()
        workers_row.addWidget(QLabel(tr("Gleichzeitige Anfragen mit eigenem Server:")))
        self.workers_input = QSpinBox()
        self.workers_input.setRange(MIN_WORKERS, MAX_WORKERS)
        self.workers_input.setValue(settings["workers"])
        self.workers_input.setToolTip(
            tr("Nur mit eigenem Server wirksam. Frag deinen Anbieter, wie viele "
            "Anfragen zugleich erlaubt sind. Die freien Server bekommen immer "
            "höchstens zwei.")
        )
        workers_row.addWidget(self.workers_input)
        workers_row.addStretch(1)
        layout.addLayout(workers_row)

        defaults = QLabel(
            tr("Freie Server:") + "\n" + "\n".join(OverpassClient.SERVERS)
        )
        defaults.setStyleSheet("color: gray;")
        layout.addWidget(defaults)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _save(self):

        servers, bad = parse_server_lines(self.servers_edit.toPlainText())

        if bad:
            QMessageBox.warning(
                self,
                tr("Overpass-Server"),
                tr("Diese Zeilen sind keine gültige Adresse (http:// oder https://):")
                + "\n\n" + "\n".join(bad[:5]),
            )
            return

        if len(servers) > MAX_SERVERS:
            QMessageBox.warning(
                self,
                tr("Overpass-Server"),
                tr("Höchstens {n} eigene Server.").format(n=MAX_SERVERS),
            )
            return

        try:
            save_settings(
                {
                    "servers": servers,
                    "only_custom": self.only_custom_checkbox.isChecked(),
                    "workers": self.workers_input.value(),
                },
                self._path,
            )
        except OSError as exc:
            QMessageBox.warning(self, tr("Overpass-Server"), str(exc))
            return

        self.accept()
