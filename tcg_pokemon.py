# -*- coding: utf-8 -*-

!pip install currex

from bs4 import BeautifulSoup
from currex import USD, EUR
from google.colab import files
import csv
import matplotlib.pyplot as plt
import pandas as pd
import re
import requests
import time

class Carta:
  def __init__(self, nombre, precio_venta, precio_compra, url):
    self.nombre = nombre
    self.precio_venta = precio_venta
    self.precio_compra = precio_compra
    self.url = url

# Subida del archivo.
print('Selecciona el archivo ".csv":')
uploaded = files.upload()

# Obtención del nombre del archivo.
nombre_archivo = list(uploaded.keys())[0]

# Lectura del archivo CSV. Se usa una lista (no un diccionario) para conservar
# las URLs repetidas, p. ej. varias copias de la misma carta.
# 'utf-8-sig' elimina el BOM que añade Excel al exportar a CSV.
registros = []

with open(nombre_archivo, 'r', encoding = 'utf-8-sig') as file:
  reader = csv.DictReader(file)
  for fila in reader:
    url = (fila.get('url') or '').strip()
    if not url:
      continue
    # El campo 'price' es opcional: si no existe o está vacío, se guarda None.
    price = (fila.get('price') or '').strip()
    registros.append((url, float(price) if price else None))

print(f"Se han cargado {len(registros)} registros")

lista_cartas = []

for i, (url, precio_compra) in enumerate(registros):
  # Pausa entre peticiones, también tras un error, para no sobrecargar el servidor.
  if i > 0:
    time.sleep(1)
    print("--------------------------------------------------")

  print(f"Procesando URL: {url}")

  # Petición.
  try:
    response = requests.get(url, timeout = 15)
  except requests.RequestException as e:
    print(f"Error de conexión: {e}")
    continue

  if response.status_code != 200:
    print(f"Error: {response.status_code}")
    continue

  print("HTML obtenido correctamente")
  soup = BeautifulSoup(response.text, 'html.parser')

  # Nombre.
  h1 = soup.find('h1', id='product_name')
  if h1 is None or not h1.contents:
    print("Error: no se ha encontrado el nombre de la carta")
    continue
  nombre = str(h1.contents[0]).strip()

  # Precio de venta (scraping).
  precio = soup.find('td', class_='price js-price')
  if precio is None:
    print("Error: no se ha encontrado el precio de la carta")
    continue
  precio_texto = precio.text.replace(',', '').strip()
  precio_numerico = re.findall(r'\d+(?:\.\d+)?', precio_texto)
  if not precio_numerico:
    print(f"Error: precio no disponible ('{precio_texto}')")
    continue
  precio_venta = USD(float(precio_numerico[0])).to(EUR)

  # Almacenamiento (precio_compra puede ser None).
  lista_cartas.append(Carta(nombre, precio_venta, precio_compra, url))

# Se indican las columnas para que el DataFrame las tenga aunque no haya cartas.
df = pd.DataFrame([{
  'nombre': carta.nombre,
  'precio_venta': round(float(str(carta.precio_venta).replace(" EUR", "").strip()), 2),
  'precio_compra': carta.precio_compra,
  'url': carta.url
} for carta in lista_cartas], columns = ['nombre', 'precio_venta', 'precio_compra', 'url'])

df_ordenado = df.sort_values('precio_venta', ascending = False)
df_ordenado

# Totales y gráfica.
if df.empty:
  print("No se ha podido obtener ninguna carta: no hay datos para la gráfica.")
else:
  total_venta = df['precio_venta'].sum()
  con_compra = df[df['precio_compra'].notna()]

  if not con_compra.empty:
    # El beneficio solo se calcula con las cartas que tienen precio de compra.
    total_compra = con_compra['precio_compra'].sum()
    total_venta_con_compra = con_compra['precio_venta'].sum()
    beneficio = total_venta_con_compra - total_compra

    etiquetas = ['Total Compra', 'Total Venta']
    valores = [total_compra, total_venta_con_compra]
    colores = ['lightcoral', 'lightgreen']
    titulo = f'Beneficio: {beneficio:.2f} EUR'

    sin_compra = len(df) - len(con_compra)
    if sin_compra > 0:
      # Hay cartas sin precio de compra: se muestra además el valor total.
      etiquetas.append('Valor total colección')
      valores.append(total_venta)
      colores.append('lightblue')
      titulo += f' ({sin_compra} carta(s) sin precio de compra excluidas del beneficio)'
  else:
    # Sin precios de compra: solo mostrar el valor total.
    etiquetas = ['Total Venta']
    valores = [total_venta]
    colores = ['lightgreen']
    titulo = f'Valor total de la colección: {total_venta:.2f} EUR'

  # Gráfica.
  plt.figure(figsize=(15, 0.5 + 0.5 * len(etiquetas)))
  plt.barh(etiquetas, valores, color = colores)
  plt.title(titulo)
  plt.xlim(0, max(valores) * 1.1)

  for index, value in enumerate(valores):
    plt.text(value, index, f'{value:.2f} EUR', va = 'center')

  plt.show()
