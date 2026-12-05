"""Build the series navigation and colophon from the public homepage."""
import re
from urllib.parse import urlsplit


def from_home(markup):
    """Keep destinations when a fragment is embedded one directory deeper."""
    def link(match):
        attr, value = match.groups()
        parts = urlsplit(value)
        if parts.scheme or parts.netloc or value.startswith("/"):
            return match[0]
        path = "index.html" + value if value.startswith("#") else value
        return f'{attr}="../{path}"'
    return re.sub(r'\b(href|src)="([^"]+)"', link, markup)


def fragment(html, pattern):
    matches = re.findall(pattern, html, re.S)
    if len(matches) != 1:
        raise ValueError("トップページの共通部分を確認してください　" + pattern)
    return matches[0]


def load_frame(home):
    header = fragment(home, r'(<div class="topbar">.*?<div class="drawer-overlay" id="drawerOverlay"></div>)')
    footer = fragment(home, r'(<footer class="colophon">.*?</footer>\s*<section class="editor-mark-section">.*?</section>)')
    theme = fragment(home, r'(<script data-theme-bootstrap>.*?</script>)')
    font = fragment(home, r'(<link href="https://fonts.googleapis.com/[^"]+" rel="stylesheet">)')
    assets = '\n'.join([theme, font, '<link rel="stylesheet" href="frame.css">',
                       '<link rel="stylesheet" href="../assets/monochrome.css">',
                       '<link rel="stylesheet" href="../assets/brand.css">',
                       '<script defer src="../assets/monochrome.js"></script>',
                       '<script defer src="frame.js"></script>'])
    assets += '\n<noscript><style>.hamburger,.drawer{display:none!important}</style></noscript>'
    return assets, from_home(header), from_home(footer)


def dated_footer(footer, label):
    footer, rows = re.subn(r'(最終更新</dt><dd>)[^<]+', lambda m:m[1]+label, footer)
    footer, signatures = re.subn(r'(最終更新：)\d{4}年\d+月\d+日', lambda m:m[1]+label, footer)
    if rows != 1 or signatures != 1:
        raise ValueError("奥付と編集者署名の更新日を確認してください")
    return footer
