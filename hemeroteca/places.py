"""Países y coordenadas aproximadas de ciudades con prensa, para situar los periódicos sin conexión."""
from .language import fold

COUNTRIES = ['España', 'Argentina', 'Bolivia', 'Chile', 'Colombia', 'Costa Rica', 'Cuba', 'Ecuador', 'El Salvador', 'Estados Unidos', 'Filipinas',
             'Guatemala', 'Honduras', 'México', 'Nicaragua', 'Panamá', 'Paraguay', 'Perú', 'Portugal', 'Puerto Rico', 'República Dominicana', 'Uruguay', 'Venezuela', 'Otro']
CITIES = {
    'España': {'Madrid': (40.42, -3.70), 'Barcelona': (41.39, 2.17), 'Santa Cruz de Tenerife': (28.47, -16.25), 'La Laguna': (28.49, -16.32),
               'La Orotava': (28.39, -16.52), 'Puerto de la Cruz': (28.41, -16.55), 'Las Palmas de Gran Canaria': (28.12, -15.43), 'Las Palmas': (28.12, -15.43),
               'Santa Cruz de La Palma': (28.68, -17.76), 'Sevilla': (37.39, -5.99), 'Valencia': (39.47, -.38), 'Bilbao': (43.26, -2.93), 'Zaragoza': (41.65, -.89),
               'Málaga': (36.72, -4.42), 'Granada': (37.18, -3.60), 'Cádiz': (36.53, -6.29), 'Córdoba': (37.88, -4.78), 'Oviedo': (43.36, -5.85), 'Gijón': (43.54, -5.66),
               'Santander': (43.46, -3.81), 'San Sebastián': (43.32, -1.98), 'La Coruña': (43.36, -8.41), 'Vigo': (42.24, -8.72), 'Murcia': (37.98, -1.13),
               'Alicante': (38.35, -.48), 'Valladolid': (41.65, -4.72), 'Salamanca': (40.97, -5.66), 'Palma': (39.57, 2.65), 'Pamplona': (42.82, -1.64), 'Almería': (36.84, -2.46)},
    'Portugal': {'Lisboa': (38.72, -9.14)}, 'Uruguay': {'Montevideo': (-34.90, -56.16), 'Salto': (-31.38, -57.96), 'Paysandú': (-32.32, -58.08)},
    'Argentina': {'Buenos Aires': (-34.60, -58.38), 'Rosario': (-32.95, -60.64), 'Córdoba': (-31.42, -64.18), 'La Plata': (-34.92, -57.95), 'Mendoza': (-32.89, -68.84)},
    'Chile': {'Santiago': (-33.45, -70.67), 'Santiago de Chile': (-33.45, -70.67), 'Valparaíso': (-33.05, -71.61), 'Concepción': (-36.83, -73.05)},
    'Bolivia': {'La Paz': (-16.50, -68.15)}, 'Paraguay': {'Asunción': (-25.28, -57.63)}, 'Perú': {'Lima': (-12.05, -77.04)},
    'Ecuador': {'Quito': (-.18, -78.47), 'Guayaquil': (-2.19, -79.89)}, 'Colombia': {'Bogotá': (4.71, -74.07), 'Medellín': (6.24, -75.58), 'Barranquilla': (10.97, -74.80)},
    'Venezuela': {'Caracas': (10.48, -66.90)}, 'Panamá': {'Panamá': (8.98, -79.52), 'Ciudad de Panamá': (8.98, -79.52)}, 'Costa Rica': {'San José': (9.93, -84.08)},
    'Nicaragua': {'Managua': (12.13, -86.25)}, 'Honduras': {'Tegucigalpa': (14.07, -87.19)}, 'El Salvador': {'San Salvador': (13.69, -89.22)},
    'Guatemala': {'Guatemala': (14.63, -90.51), 'Ciudad de Guatemala': (14.63, -90.51)}, 'México': {'Ciudad de México': (19.43, -99.13), 'México': (19.43, -99.13),
        'Guadalajara': (20.67, -103.35), 'Monterrey': (25.69, -100.32), 'Veracruz': (19.17, -96.13), 'Mérida': (20.97, -89.62)},
    'Cuba': {'La Habana': (23.11, -82.37), 'Santiago de Cuba': (20.02, -75.82), 'Camagüey': (21.38, -77.92), 'Cienfuegos': (22.15, -80.44)},
    'República Dominicana': {'Santo Domingo': (18.49, -69.93)}, 'Puerto Rico': {'San Juan': (18.47, -66.11)},
    'Estados Unidos': {'Nueva York': (40.71, -74.01), 'Los Ángeles': (34.05, -118.24), 'San Antonio': (29.42, -98.49), 'Tampa': (27.95, -82.46)},
    'Filipinas': {'Manila': (14.60, 120.98)},
}


def locate(city, country):
    for name, point in CITIES.get(country, {}).items():
        if fold(name) == fold(city.strip()):
            return point
    return None, None
