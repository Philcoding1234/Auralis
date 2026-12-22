"""Offline-only WebKitGTK. Fail closed if its content sandbox is unavailable."""
from urllib.parse import urlsplit,unquote,quote
import os,mimetypes
from .storage import child,read,check

def view(path,entry):
    import gi
    gi.require_version("WebKit2","4.1")
    from gi.repository import WebKit2 as W, Gio, GLib
    check(not os.getenv("WEBKIT_DISABLE_SANDBOX_THIS_IS_DANGEROUS") and os.getuid()!=0,"WebKit-Sandbox erforderlich")
    ctx=W.WebContext.new_ephemeral()
    ctx.set_sandbox_enabled(True)
    check(ctx.get_sandbox_enabled(),"WebKit-Sandbox nicht aktiv")
    mgr=ctx.get_website_data_manager()
    proxy=W.NetworkProxySettings.new("http://127.0.0.1:1",None)
    mgr.set_network_proxy_settings(W.NetworkProxyMode.CUSTOM,proxy)
    policy=("default-src 'none'; script-src aur: 'unsafe-inline'; style-src aur: 'unsafe-inline'; "
            "img-src aur: data: blob:; media-src aur: blob:; font-src aur: data:; connect-src aur:; "
            "base-uri 'none'; form-action 'none'; frame-src 'none'; object-src 'none'")
    def supply(request,*_):
        try:
            u=urlsplit(request.get_uri())
            check(u.netloc=="local","Host")
            resource=child(path,unquote(u.path[1:]))
            data=read(resource,32<<20)
            mime=mimetypes.guess_type(str(resource))[0] or "application/octet-stream"
            if mime=="text/html":
                data=('<meta http-equiv="Content-Security-Policy" content="'+policy+'">').encode()+data
            elif mime in ("image/svg+xml","application/xhtml+xml","application/xml","text/xml"):
                raise ValueError("Aktives Dokument gesperrt")
        except Exception:
            data,mime=b"","text/plain"
        stream=Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(data))
        request.finish(stream,len(data),mime)
    check(entry.lower().endswith((".htm",".html")),"HTML-Einstieg erforderlich")
    ctx.register_uri_scheme("aur",supply,None)
    ctx.get_security_manager().register_uri_scheme_as_local("aur")
    web=W.WebView.new_with_context(ctx)
    settings=web.get_settings()
    for name in ("enable-webrtc","enable-media-stream","enable-dns-prefetch","enable-developer-extras",
                 "javascript-can-open-windows-automatically","allow-file-access-from-file-urls",
                 "allow-universal-access-from-file-urls","enable-plugins","enable-html5-local-storage"):
        if settings.find_property(name):
            settings.set_property(name,False)
    settings.set_enable_webgl(True)
    url="aur://local/"+quote(entry)
    def decide(_,decision,kind):
        if kind in (W.PolicyDecisionType.NAVIGATION_ACTION,W.PolicyDecisionType.NEW_WINDOW_ACTION):
            if kind==W.PolicyDecisionType.NEW_WINDOW_ACTION or decision.get_navigation_action().get_request().get_uri()!=url:
                decision.ignore()
                return True
        return False
    web.connect("decide-policy",decide)
    web.connect("permission-request",lambda _,r:r.deny() or True)
    web.connect("run-file-chooser",lambda _,r:r.cancel() or True)
    web.connect("script-dialog",lambda *_:True)
    ctx.connect("download-started",lambda _,d:d.cancel())
    web.set_is_muted(True)
    web.load_uri(url)
    return web

def probe(path,entry):
    import gi
    gi.require_version("Gtk","3.0")
    from gi.repository import Gtk,GLib
    check(Gtk.init_check()[0],"Webprüfung braucht eine grafische Sitzung")
    web=view(path,entry)
    from gi.repository import WebKit2 as W
    window=Gtk.OffscreenWindow()
    window.add(web)
    result=[]
    def changed(_,event):
        if event==W.LoadEvent.FINISHED:
            result.append(True)
            Gtk.main_quit()
    def failed(*_):
        result.append(False)
        Gtk.main_quit()
        return True
    web.connect("load-changed",changed)
    web.connect("load-failed",failed)
    window.show_all()
    GLib.timeout_add_seconds(10,failed)
    Gtk.main()
    window.destroy()
    check(result and result[0],"WebKit konnte die HTML-Seite nicht laden")
