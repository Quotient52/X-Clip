"""Modern dark theme stylesheet for X-Clip."""

from __future__ import annotations

DARK_STYLESHEET = """
QWidget {
    background-color: #111318;
    color: #E6E9F0;
    font-family: "Segoe UI", "SF Pro Text", "Inter", sans-serif;
    font-size: 13px;
}

#Sidebar {
    background-color: #161922;
    border-right: 1px solid #242936;
}

#BrandTitle {
    font-size: 22px;
    font-weight: 700;
    color: #FFFFFF;
    background: transparent;
}

#BrandSubtitle {
    font-size: 12px;
    color: #7D8599;
    background: transparent;
}

#BrandIcon {
    background: transparent;
}

#ViewTitle {
    font-size: 20px;
    font-weight: 600;
    color: #FFFFFF;
}

#NavButton {
    text-align: left;
    padding: 10px 14px;
    border-radius: 8px;
    border: none;
    background: transparent;
    color: #A0A8BD;
    font-weight: 500;
}

#NavButton:hover {
    background-color: #1F2430;
    color: #FFFFFF;
}

#NavButton:checked {
    background-color: #2563EB;
    color: #FFFFFF;
}

#StatusCard, #SettingsCard, #ClipCard {
    background-color: #181C26;
    border: 1px solid #252B3B;
    border-radius: 12px;
}

#StatusPill {
    padding: 6px 10px;
    border-radius: 12px;
    font-size: 12px;
    font-weight: 600;
    background-color: #2B2429;
    color: #FCA5A5;
}

#StatusPill[active="true"] {
    background-color: #143326;
    color: #4ADE80;
}

#HotkeyHint, #StatusHint, #EmptyHint {
    color: #8C95AA;
    font-size: 12px;
    background: transparent;
}

#PrimaryButton {
    background-color: #2563EB;
    color: #FFFFFF;
    border: none;
    border-radius: 8px;
    padding: 8px 14px;
    font-weight: 600;
}

#PrimaryButton:hover {
    background-color: #1D4ED8;
}

#PrimaryButton:disabled {
    background-color: #27324A;
    color: #6B7280;
}

#SecondaryButton {
    background-color: #212634;
    color: #E6E9F0;
    border: 1px solid #30374A;
    border-radius: 8px;
    padding: 8px 14px;
}

#SecondaryButton:hover {
    background-color: #2A3142;
}

#DangerButton {
    background-color: #3B1E24;
    color: #FCA5A5;
    border: 1px solid #5B2933;
    border-radius: 8px;
    padding: 6px 10px;
}

#DangerButton:hover {
    background-color: #51252D;
}

QLineEdit, QComboBox {
    background-color: #12151D;
    border: 1px solid #2C3345;
    border-radius: 8px;
    padding: 7px 10px;
    color: #E6E9F0;
}

QLineEdit:focus, QComboBox:focus {
    border-color: #3B82F6;
}

QScrollArea {
    background: transparent;
    border: none;
}

QCheckBox {
    spacing: 8px;
    background: transparent;
}
"""
