"""Comprueba que la instalación lee una imagen y reconoce nombres."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from hemeroteca.accents import correct
from hemeroteca.language import find_mentions
from hemeroteca.ocr import transcribe

image = Image.new('RGB', (700, 90), 'white')
ImageDraw.Draw(image).text((20, 25), 'Mercedes Pinto en Montevideo', fill='black', font=ImageFont.load_default(36))
text = transcribe(np.asarray(image))['text']
names = [m['surface'] for m in find_mentions('Mercedes Pinto llegó ayer a Montevideo.')]
assert 'Montevideo' in text and 'Montevideo' in names and correct('Anoche hablo el poeta con los musicos.')[0] == 'Anoche habló el poeta con los músicos.'
print('Todo correcto.')
