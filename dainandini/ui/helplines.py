"""Crisis helplines shown by the app itself, so they never depend on Gemini.

The numbers match CRISIS_RESOURCES in prompts.py; a test checks that.
"""
import streamlit as st

TELE_MANAS = '<a href="tel:14416">14416</a>'
TELE_MANAS_TOLL_FREE = '<a href="tel:18008914416">1-800-891-4416</a>'
US_LIFELINE = '<a href="tel:988">988</a>'
EMERGENCY_INDIA = '<a href="tel:112">112</a>'

# st.html keeps the tel: links, so the numbers can be tapped on a phone


def show_line():
    """One quiet line for every screen where people write."""
    st.html(
        f'<div class="dn-helplines" role="note">In crisis? {TELE_MANAS} (India), {US_LIFELINE} (US) '
        "or local emergency services.</div>"
    )


def show_box():
    """The full list, shown when Gemini couldn't answer."""
    st.html(f"""
        <div class="dn-helplines-box" role="note">
            <strong>If you are in crisis or might hurt yourself, please reach out now.</strong>
            <ul>
                <li>India: Tele-MANAS, {TELE_MANAS} or {TELE_MANAS_TOLL_FREE} (free, 24/7)</li>
                <li>US: call or text {US_LIFELINE} (Suicide &amp; Crisis Lifeline)</li>
                <li>Anywhere else, or in immediate danger: your local emergency services ({EMERGENCY_INDIA} in India)</li>
            </ul>
        </div>
    """)
