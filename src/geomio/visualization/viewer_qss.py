"""Qt appearance for the geometry viewer."""

STYLE = """
QWidget { color: #253b50; font-size: 13px; }
QFrame#bar { background: #ffffff; min-height: 49px; border-bottom: 1px solid #d5dfe6; }
QTabBar::tab { color: #52677a; padding: 0 10px; height: 46px; border-bottom: 3px solid transparent; }
QTabBar::tab:hover { background: #f4f8fa; }
QTabBar::tab:selected { color: #076961; background: #eff9f7; border-bottom-color: #0d958b; }
QPushButton#close { border: none; background: transparent; padding: 0; border-radius: 4px; }
QPushButton#close:hover { background: #d6e5e9; }

QFrame#panel { background: #ffffff; border-left: 1px solid #d5dfe6; }
QFrame#rule { background: #e2e9ee; min-height: 1px; max-height: 1px; margin: 5px 0; }
QFrame#info { background: #f3f7fa; border: 1px solid #e1e9ef; border-radius: 9px; }
QLabel#section, QLabel#model { font-size: 14px; font-weight: bold; color: #182f44; }
QLabel#family { color: #086d66; background: #d9f1ed; padding: 3px 7px; border-radius: 5px; font-size: 11px; font-weight: bold; }
QLabel#metric { color: #60768a; font-size: 12px; }
QLabel#count { color: #243d53; font-size: 17px; font-weight: bold; }
QLabel#status { background: #f7f9fb; padding: 4px 16px; border-top: 1px solid #d6e0e7; color: #52687a; font-size: 12px; }
QPushButton, QComboBox, QDoubleSpinBox { background: #ffffff; border: 1px solid #cddae4; min-height: 20px; padding: 5px 10px; border-radius: 6px; }
QPushButton:hover, QComboBox:hover, QDoubleSpinBox:hover { background: #f0f9f8; border-color: #65b3af; }
QPushButton:focus, QComboBox:focus, QDoubleSpinBox:focus { border-color: #13998e; }
QPushButton:pressed { background: #cbeae6; }
QPushButton#fit { background: #f1f6fa; color: #2d5268; border-color: #dce6ee; }
QPushButton#fit:hover { background: #e4eef5; }
QPushButton#toggle:checked { background: #e1f5f1; color: #056961; border-color: #79c7be; }
QPushButton#toggle:checked:hover { background: #c9eee8; }
QPushButton#open { background: #087f78; color: white; border-color: #087f78; font-weight: bold; padding: 5px 14px; }
QPushButton#open:hover { background: #056b65; }
QComboBox { padding-right: 28px; }
QComboBox::drop-down { border: none; width: 24px; }
QComboBox::down-arrow { image: none; }
QComboBox QAbstractItemView { background: white; color: #253b50; padding: 4px; border: 1px solid #cddae4; selection-background-color: #ddf3ef; selection-color: #056961; }
QComboBox:disabled { background: #f5f8fa; color: #708598; }
QLabel#value { color: #086d66; font-size: 12px; font-weight: bold; padding: 2px 7px; background: #e8f6f3; border-radius: 5px; }
QSlider { min-height: 16px; }
QSlider::groove:horizontal { height: 4px; background: #e2eaf0; border-radius: 2px; }
QSlider::sub-page:horizontal { background: #15998e; border-radius: 2px; }
QSlider::handle:horizontal { background: #ffffff; border: 2px solid #098079; width: 10px; margin: -5px 0; border-radius: 7px; }
QSlider::handle:horizontal:hover { background: #cdf1eb; }
QScrollBar:vertical { width: 8px; background: white; }
QScrollBar::handle:vertical { background: #c6d4df; border-radius: 4px; min-height: 24px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
"""
