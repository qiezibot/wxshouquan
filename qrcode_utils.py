"""Generate QR code for WeChat auth URL."""
import qrcode
import sys
from io import BytesIO
import base64

def generate_qrcode_base64(url: str) -> str:
    """Generate QR code and return as base64 data URI."""
    qr = qrcode.QRCode(
        version=2,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=2,
    )
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = BytesIO()
    img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode()
    return f"data:image/png;base64,{b64}"


# Test
if __name__ == "__main__":
    url = ("https://open.weixin.qq.com/connect/app/qrconnect"
           "?appid=wx95a3a4d7c627e07d"
           "&bundleid=com.tencent.tmgp.sgame"
           "&scope=snsapi_base,snsapi_userinfo,snsapi_friend,snsapi_message"
           "&state=weixin")
    result = generate_qrcode_base64(url)
    print(f"Generated QR code: {len(result)} chars")
    print(f"Starts with: {result[:50]}...")
