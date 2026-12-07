"""Single source of truth for the workshop identity (web and PDF).

To change any detail, or to replace the text logo with a real file, edit only
this module.
"""

NAME = "FT MOTORS"
TAGLINE = "Tu vehículo en manos expertas"
PHONE = "+54 9 11 5429 6017"
ADDRESS = "Av. Dardo Rocha 1891 (Ruta 25), Pilar, Buenos Aires"
TITULAR = "Germán Tomkowicz"
CUIT = "20-24786339-8"

# Text logo, used when no logo file is set.
LOGO_TEXT = NAME
# Logo image for budget PDFs (path under static/), black on transparent.
# Empty -> text logo.
PDF_LOGO_STATIC_PATH = "tallerweb/logo-ft-motors-pdf.png"
# Logo for the web header (path under static/). The header is black in both
# themes, so site.css shows this black-on-transparent file inverted to white.
# Empty -> text logo.
LOGO_STATIC_PATH = PDF_LOGO_STATIC_PATH

IDENTITY = {
    "name": NAME,
    "tagline": TAGLINE,
    "phone": PHONE,
    "address": ADDRESS,
    "titular": TITULAR,
    "cuit": CUIT,
    "logo_text": LOGO_TEXT,
    "logo_static_path": LOGO_STATIC_PATH,
}


def identity(request=None):
    """Template context processor exposing the identity as ``workshop``."""
    return {"workshop": IDENTITY}
