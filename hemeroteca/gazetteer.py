"""Nombres de lugar y de pila frecuentes en la prensa hispánica de la época, y palabras que anuncian una persona, un lugar o una institución."""
from .language import fold


def _set(text):
    return {' '.join(fold(x).split()) for x in text.split(',') if x.strip()}


PLACES = _set('''España, Francia, Italia, Portugal, Alemania, Inglaterra, Gran Bretaña, Escocia, Irlanda, Bélgica, Holanda, Suiza, Austria, Hungría, Polonia, Rusia, Grecia, Turquía,
Rumania, Rumanía, Bulgaria, Checoslovaquia, Yugoslavia, Servia, Serbia, Suecia, Noruega, Dinamarca, Finlandia, Luxemburgo, Mónaco, Marruecos, Argelia, Túnez, Egipto, Etiopía, Abisinia, Palestina,
Siria, Persia, India, Indochina, China, Japón, Siam, Java, Australia, Canadá, Estados Unidos, Norteamérica, Sudamérica, Suramérica, Hispanoamérica, Iberoamérica, Centroamérica, América, América del Sur,
América Latina, América del Norte, Repúblicas Sud-Americanas, México, Méjico, Nueva España, Cuba, Puerto Rico, Santo Domingo, Haití, Guatemala, Honduras, El Salvador, Nicaragua, Costa Rica, Panamá, Colombia, Venezuela,
Ecuador, Perú, Bolivia, Chile, Argentina, Uruguay, Paraguay, Brasil, Filipinas, Europa, Asia, África, Oceanía, Nuevo Mundo, Viejo Mundo, Oriente, Extremo Oriente, Occidente,
Andalucía, Aragón, Asturias, Baleares, Canarias, Cantabria, Castilla, Castilla la Vieja, Castilla la Nueva, Cataluña, Extremadura, Galicia, La Mancha, León, Murcia, Navarra, Valencia, Vasconia, Vizcaya, Guipúzcoa,
Álava, Madrid, Barcelona, Sevilla, Zaragoza, Málaga, Granada, Córdoba, Cádiz, Jaén, Huelva, Almería, Bilbao, San Sebastián, Santander, Oviedo, Gijón, Avilés, Luarca, La Coruña, Coruña, Lugo, Orense, Pontevedra, Vigo,
Santiago de Compostela, Salamanca, Valladolid, Burgos, Ávila, Segovia, Soria, Palencia, Zamora, Toledo, Aranjuez, Alcalá de Henares, Cuenca, Guadalajara, Ciudad Real, Albacete, Alicante, Castellón, Tarragona, Lérida, Gerona,
Huesca, Teruel, Logroño, Pamplona, Badajoz, Cáceres, Mérida, Palma, Palma de Mallorca, Mallorca, Menorca, Ibiza, Tenerife, Las Palmas, Ceuta, Melilla, Tánger, Tetuán, Gibraltar, El Escorial, Montserrat, Montjuich, Sitges,
París, Versalles, Trianón, Tullerías, Marsella, Lyon, Burdeos, Niza, Cannes, Biarritz, Tours, Chartres, Rennes, Estrasburgo, Reims, Rouen, Bretaña, Normandía, Provenza, Borgoña, Lourdes, Londres, Oxford, Cambridge, Liverpool, Buckingham, Edimburgo,
Dublín, Bruselas, Amberes, Brujas, Gante, Lieja, Amsterdam, La Haya, Rotterdam, Ginebra, Berna, Zurich, Lausana, Berlín, Munich, Hamburgo, Dresde, Leipzig, Colonia, Hannover, Magdeburgo, Postdam, Potsdam, Stuttgart, Wurtemberg, Weimar, Viena,
Salzburgo, Budapest, Praga, Varsovia, Cracovia, Belgrado, Bucarest, Sofía de Bulgaria, Atenas, Constantinopla, Estambul, Roma, Milán, Florencia, Venecia, Nápoles, Turín, Génova, Bolonia, Verona, Pisa, Sicilia, Vaticano, Lisboa, Oporto, Coimbra,
Moscú, Petrogrado, San Petersburgo, Leningrado, Estocolmo, Copenhague, Oslo, Jerusalén, Nazaret, Meca, La Meca, El Cairo, Cairo, Alejandría, Bagdad, Damasco, Tokio, Shanghai, Shanghái, Pekín, Hong Kong, Hongkong, Singapur, Bombay, Calcuta,
Nueva York, New York, Washington, Chicago, Boston, Filadelfia, San Francisco, Los Ángeles, Hollywood, Nueva Orleans, California, Florida, Texas, Miami, Tampa, Habana, La Habana, Matanzas, Santiago de Cuba, Camagüey, Cienfuegos, Pinar del Río, Santa Clara,
Marianao, Vedado, El Vedado, San Juan de Puerto Rico, Ponce, Mayagüez, Caguas, Arecibo, Manila, Cebú, Iloilo, Negros, Luzón, Mindanao, Visayas, Bisayas, Batangas, Cavite, Baguio, Zamboanga, Quezon, Bacolod, La Carlota, Panay, Leyte, Samar, Intramuros,
Buenos Aires, Montevideo, Santiago de Chile, Valparaíso, Lima, Cuzco, Quito, Guayaquil, Bogotá, Caracas, La Paz, Asunción, Río de Janeiro, Sao Paulo, San Pablo, Rosario, La Plata, Veracruz, Puebla, Nepantla, Teotihuacan, San Juan de Teotihuacan,
Mediterráneo, Atlántico, Pacífico, Mare Nostrum, Cantábrico, Adriático, Pirineos, Pirineo, Alpes, Andes, Sierra Nevada, Guadarrama, Tajo, Ebro, Duero, Guadalquivir, Manzanares, Sena, Támesis, Rhin, Rin, Danubio, Volga, Nilo, Ganges,
Mississipi, Misisipi, Mississippi, Amazonas, Orinoco, Galias, Tesalia, Queronea, Esparta, Troya, Cartago, Babilonia, Nigricia, Sevres, Península, Babia, Antillas, Morro, Sud-América''')

GIVEN = _set('''Adán, Adela, Adelaida, Adelina, Adolfo, Agustín, Alberto, Alejandra, Alejandro, Alfonsina, Alfonso, Alfredo, Alicia, Álvaro, Amalia, Amelia, Ana, Andrea, Andrés, Ángel, Ángela, Ángeles, Anita, Antonia, Antonio, Arturo, Asunción, Aurelia,
Aurora, Baltasar, Bartolo, Bartolomé, Basilio, Beatriz, Benito, Bernarda, Bernardo, Berta, Blanca, Camila, Camilo, Carlitos, Carlos, Carlota, Carmen, Carmencita, Carolina, Catalina, Cecilia, Celia, César, Clara, Claudio, Clotilde, Concha, Conchita, Consuelo,
Constantino, Cristina, Cristóbal, Daniel, David, Delmira, Diego, Dolores, Domingo, Dorotea, Eduardo, Elena, Elisa, Elisabeth, Eloísa, Elvira, Emilia, Emilio, Encarnación, Enrique, Epifanio, Ernestina, Ernesto, Esteban, Ester, Eugenia, Eugenio, Eulalia, Eva,
Federico, Felipe, Félix, Fernanda, Fernando, Fernandito, Fidel, Francisca, Francisco, Fuencisla, Gabriel, Gabriela, Gaspar, Georges, Gerardo, Germán, Gertrudis, Gloria, Gregorio, Guadalupe, Guillermo, Gustavo, Halma, Héctor, Herminia, Hipólita, Hortensia, Ignacio, Inés,
Irene, Isaac, Isabel, Isabelita, Isadora, Jacinta, Jacinto, Jaime, Javier, Jesusa, Joaquín, Joaquina, Jorge, José, Josefa, Josefina, Juan, Juana, Juanita, Juanito, Julia, Julián, Julieta, Julio, Julita, Laura, Leonor, Leopoldo, Lola, Lolita, Lope, Lorenzo, Lucas, Lucía, Luciano,
Luis, Luisa, Luisito, Magda, Magdalena, Manolito, Manolo, Manuel, Manuela, Marcelino, Marcos, Margaret, Margarita, María, Mariana, Mariano, Marina, Mario, Marta, Martín, Mary, Matilde, Mauricio, Melchor, Mercedes, Miguel, Miguelito, Natalia, Nicolás, Nieves, Octavio, Olga, Óscar,
Pablo, Paco, Paquito, Paquita, Pastora, Patricio, Paula, Paulette, Pedrito, Pedro, Pepe, Pepita, Pepito, Pepitín, Petra, Pilar, Pili, Quintín, Rafael, Ramiro, Ramón, Ramona, Raúl, Ricardo, Rita, Roberto, Rodolfo, Rodrigo, Roque, Rosa, Rosalía, Rosario, Rosita, Rufa, Salvador, Santiago, Sara,
Sebastián, Simón, Sofía, Soledad, Susana, Teodoro, Teresa, Teresita, Tomás, Toribio, Trinidad, Valentín, Valeriana, Valeriano, Vicente, Víctor, Victoria, Violeta, Virginia, Zenobia, Juan Antonio, Juan Javier, José Ramón, María Luz, María Teresa''')

# Apellidos que también son palabras corrientes, y personas a las que se cita con un solo nombre.
SURNAMES = _set('''Bolívar, Hidalgo, Martí, Colón, Cortés, Cervantes, Quevedo, Calderón, Góngora, Quintero, Codina, Benavente, Galdós, Zorrilla, Chamizo, Espronceda, Bécquer, Campoamor, Clarín, Valera, Pereda, Larra, Azorín, Baroja, Unamuno, Marquina,
Machado, Lorca, Alberti, Guillén, Salinas, Diego, Cernuda, Rizal, Recto, Balmori, Apóstol, Mabini, Dante, Petrarca, Shakespeare, Byron, Milton, Goethe, Schiller, Heine, Ibsen, Tolstoi, Molière, Racine, Corneille, Voltaire, Rousseau, Balzac, Zola, Hugo, Flaubert, Baudelaire, Verlaine,
Poe, Wilde, Shaw, Dickens, Camoens, Homero, Virgilio, Horacio, Ovidio, Platón, Sócrates, Aristóteles, Cicerón, Séneca, Beethoven, Mozart, Bach, Chopin, Wagner, Schubert, Falla, Albéniz, Granados, Velázquez, Goya, Murillo, Greco, Zuloaga, Sorolla, Rubens, Rembrandt, Leonardo, Rafael, Watteau,
Napoleón, Lenin, Mussolini, Hitler, Azaña, Lerroux, Maura, Machaquito, Cristo, Jesucristo, Buda, Mahoma, Colette, Cleopatra, Safo, Venus, Hércules, Atenea, Minerva, Zeus, Júpiter, Apolo, Adonis, Teseo, Pentesilea, Andrómeda, Diana, Eros, Cupido, Baco''')
# Solo cuentan como periódico entre comillas o precedidos de «diario», «periódico» o «revista».
PRESS = _set('''La Voz, El Sol, La Vanguardia, El Mundo, El Debate, El Imparcial, El Liberal, La Libertad, El Heraldo, Heraldo de Madrid, ABC, A B C, Ahora, Estampa, Crónica, Blanco y Negro, Mundo Gráfico, La Esfera, La Nación, Diario de la Marina, La Opinión, El Renacimiento,
La Correspondencia de Puerto Rico, Puerto Rico Ilustrado, Carteles, Bohemia, Social, Excélsior, El Día Gráfico, La Publicidad, La Época, Informaciones, Luz, Gente Menuda, El Hogar, Caras y Caretas, Excelsior, La Defensa, El Comercio''')

# Llevan mayúscula y no son personas, lugares ni instituciones.
OTHER = _set('''Dios, Navidad, Navidades, Nochebuena, Nochevieja, Año Nuevo, Semana Santa, Carnaval, Reyes, Reyes Magos, Gran Guerra, Edad Media, Renacimiento, Revolución, Premio Nobel, Medalla Davy, República, Belén, Portal de Belén, Dictadura''')
# No son nombres, aunque el periódico las escriba con mayúscula.
NEVER = _set('''mama, papa, mamá, papá, mamaíta, mamamita, papaíto, abuelito, abuelita, abuelo, abuela, chico, chica, hombre, mujer, patria, humanidad, presidente, administrador, director, señor, señora, niño, niña, naturaleza, vida, muerte, amor, poesía, ciencia, arte,
historia, instituto, universidad, junta, asamblea, comité, estado, prensa, sección, directiva, dictadura, compañía, español, española, españoles, filipino, filipinos, licenciada, doctora, doctor, ministro, rey, reina, reyes, santa, santo, virgen''')

PERSON_BEFORE = _set('''tía, tío, miss, míster, mister, madame, mademoiselle, monsieur, mme, mlle, sor, fray, señorita, señor, señora, don, doña, prima, primo, hermana, hermano, princesa, príncipe, enano, ratoncito, marquesa, marqués, condesa, conde, duque, duquesa, sr, sra, srta,
llamada, llamado, llama, llamaba, pobre, pequeño, pequeña, amigo, amiga, actriz, escritor, escritora, poeta, poetisa, pintor, maestro, doña''')
PLACE_BEFORE = _set('en, desde, hacia, ciudad, calle, plaza, provincia, puerto, isla, islas, río, monte, pueblo, villa, barrio, playa, playas')
SPEECH = _set('''dice, dijo, decia, pregunta, pregunto, preguntaba, grita, grito, gritaba, responde, respondio, contesta, contesto, contestaba, exclama, exclamo, murmura, murmuro, replica, replico, añade, añadio, susurra, susurro, explica, explico, asegura, aseguro, suspira, suspiro, protesta, protesto,
interrumpe, interrumpio, repite, repitio, piensa, penso, pensaba, quiere, queria, quiso, llora, lloro, lloraba, rie, reia, sonrie, sonrio, corre, corrio, mira, miro, miraba, sabe, sabia, oye, oyo, llama, llamo, saco, tuvo, tenia, tiene, esperaba, empezo, empieza, estaba, habia, ha, fue, era, es,
se, le, les, lo, la, no, tambien, y, estuvo, puso, pone, va, iba, vio, ve, queda, quedo, entra, entro, sube, subio, sale, salio, toma, tomo, aprende, envuelve, creia, cree, duerme, juega, jugaba''')
SPEECH_BEFORE = SPEECH - _set('es, era, se, le, les, lo, la, no, y, ha, fue, tambien, habia, tiene, tenia, va, iba')

ORG_HEAD = _set('''asociación, centro, ateneo, universidad, academia, instituto, sociedad, comité, junta, federación, confederación, sindicato, partido, ministerio, ayuntamiento, diputación, residencia, casa de salud, casa del pueblo, caja, compañía, banco, museo, biblioteca, colegio, escuela, facultad, liga, unión,
círculo, club, lyceum, editorial, agencia, diario, revista, heraldo, periódico, colonia española, delegación, cruz roja, cámara, senado, congreso, cortes, conservatorio, orquesta, quinta de, plantel, hijas de, hijos de, generalidad, consulado, embajada, academia, sorbona''')
PLACE_HEAD = _set('''teatro, palacio, calle, plaza, paseo, calzada, avenida, puerta, monte, sierra, río, isla, islas, golfo, bahía, cabo, puerto, convento, iglesia, catedral, basílica, ermita, castillo, parque, jardín, jardines, patio, salón, hotel, café, casita, barrio, estación, playa, san juan de''')


def heads(name, words):
    flat = fold(name)
    return any(flat == w or flat.startswith(w + ' ') for w in words)
