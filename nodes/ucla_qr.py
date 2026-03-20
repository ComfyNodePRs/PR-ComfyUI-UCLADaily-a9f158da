"""
QR code utility for UCLA Daily deep dive cards.
Generates PIL images of QR codes for event URLs.
"""


def make_qr(url, box_size=10, border=2, fill_color="white", back_color="transparent"):
    """
    Generate a QR code PIL image for the given URL.

    Returns a PIL Image (RGBA if transparent background, RGB otherwise).
    """
    try:
        import qrcode
    except ImportError:
        # Fallback: return a placeholder square
        from PIL import Image, ImageDraw
        sz = box_size * 21 + border * 2 * box_size
        img = Image.new("RGB", (sz, sz), (255, 255, 255))
        d = ImageDraw.Draw(img)
        d.rectangle([(4, 4), (sz - 4, sz - 4)], outline=(0, 0, 0), width=2)
        d.text((sz // 4, sz // 2 - 6), "QR", fill=(0, 0, 0))
        return img

    qr = qrcode.QRCode(
        version=None,  # auto-size
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=box_size,
        border=border,
    )
    qr.add_data(url)
    qr.make(fit=True)

    if back_color == "transparent":
        # Generate with white bg, then make bg transparent
        img = qr.make_image(fill_color=fill_color, back_color="white").convert("RGBA")
        datas = img.getdata()
        new_data = []
        for item in datas:
            # Make white pixels transparent
            if item[0] > 240 and item[1] > 240 and item[2] > 240:
                new_data.append((255, 255, 255, 0))
            else:
                # Keep QR modules with desired fill color
                if isinstance(fill_color, tuple):
                    new_data.append((*fill_color[:3], 255))
                else:
                    new_data.append((*item[:3], 255))
        img.putdata(new_data)
        return img
    else:
        return qr.make_image(fill_color=fill_color, back_color=back_color).convert("RGBA")
