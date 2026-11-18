from linkpruefer.cli import main, pruefe


def test_pruefe(server_url):
    assert pruefe(server_url + "/") == (server_url + "/", "200")
    assert pruefe(server_url + "/gibtsnicht")[1] == "404"


def test_main_rueckgabe(server_url, capsys):
    assert main([server_url + "/"]) == 0
    assert main([server_url + "/", server_url + "/gibtsnicht"]) == 1
    assert "404" in capsys.readouterr().out
