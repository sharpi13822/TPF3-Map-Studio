import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QRect
from PySide6.QtWidgets import QApplication, QScrollArea

from src.gui.network_dialog import NetworkDialog

_APP = QApplication.instance() or QApplication([])


def _dialog():
    # Der Konstruktor braucht Auswahl und OSM-Daten erst beim Berechnen.
    return NetworkDialog(None, None, None)


class NetworkDialogScrollTest(unittest.TestCase):

    def test_einstellungen_liegen_in_scrollflaeche(self):
        dialog = _dialog()
        scroll = dialog._scroll_area
        self.assertIsInstance(scroll, QScrollArea)
        self.assertTrue(scroll.widgetResizable())

        content = scroll.widget()
        for widget in (dialog.bridge_box, dialog.dedupe_box, dialog.margin_spin):
            self.assertTrue(content.isAncestorOf(widget))

    def test_status_und_knoepfe_bleiben_ausserhalb_der_scrollflaeche(self):
        dialog = _dialog()
        content = dialog._scroll_area.widget()

        for widget in (
            dialog.status_label,
            dialog.compute_button,
            dialog.write_button,
            dialog.station_button,
        ):
            self.assertFalse(content.isAncestorOf(widget))
            self.assertTrue(dialog.isAncestorOf(widget))

    def test_startgroesse_passt_auf_kleinen_bildschirm(self):
        dialog = _dialog()
        dialog._fit_to_screen(QRect(0, 0, 1280, 720))

        self.assertLessEqual(dialog.width(), 1280)
        self.assertLessEqual(dialog.height(), 720)


if __name__ == "__main__":
    unittest.main()
