import io

import pytest

from core.storage.local import LocalStorage


def test_put_open_immutable_and_traversal(tmp_path) -> None:  # type: ignore[no-untyped-def]
    s = LocalStorage(tmp_path)
    s.put("t1/abc", io.BytesIO(b"hello"))
    assert s.exists("t1/abc") and s.open("t1/abc").read() == b"hello"
    with pytest.raises(FileExistsError):
        s.put("t1/abc", io.BytesIO(b"other"))
    with pytest.raises(ValueError):
        s.put("../escape", io.BytesIO(b"x"))
    s.delete("t1/abc")
    assert not s.exists("t1/abc")
