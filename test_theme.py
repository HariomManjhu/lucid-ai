import streamlit as st
import streamlit.components.v1 as components

st.markdown('<button id="my-btn">Click me</button>', unsafe_allow_html=True)

components.html("""
<script>
const btn = window.parent.document.getElementById('my-btn');
if (btn) {
    btn.addEventListener('click', () => {
        window.parent.document.documentElement.style.background = "red";
        alert("Clicked!");
    });
}
</script>
""", height=0, width=0)
