import pathlib, re
SRC=(pathlib.Path(__file__).parent.parent/"main.py").read_text()
def test_no_bare_messagebox():
    assert not re.search(r'messagebox\.(show|ask)', SRC)
    assert 'getattr(messagebox, kind)(title, message,' in SRC
    assert 'parent=self' in SRC
def test_filedialog_parented():
    for m in re.finditer(r'filedialog\.(askopenfilename|askdirectory)\((.*?)title=', SRC, re.S):
        assert 'parent=self' in m.group(2)
def test_raise_and_release():
    for token in ('deiconify','lift()','"-topmost", True','focus_force','"-topmost", False'):
        assert token in SRC
if __name__=="__main__":
    test_no_bare_messagebox(); test_filedialog_parented(); test_raise_and_release(); print("ok")
