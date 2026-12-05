import re

import pyodbc

from main import get_connection_string


INDEX_PAIRS = [
    ("Gibbering Mouther", "Abocanhador Matraqueante", 157, 13),
    ("Vulture", "Abutre", 339, 317),
    ("Giant Vulture", "Abutre Gigante", 329, 317),
    ("Giant Eagle", "Águia Gigante", 324, 317),
    ("Giant Elk", "Alce Gigante", 325, 318),
    ("Androsphinx", "Androesfinge", 281, 133),
    ("Water Weird", "Anomalia da Água", 299, 21),
    ("Wraith", "Aparição", 302, 22),
    ("Spider", "Aranha", 337, 318),
    ("Giant Spider", "Aranha Gigante", 328, 319),
    ("Phase Spider", "Aranha Interplanar", 334, 319),
    ("Giant Wolf Spider", "Aranha-Lobo Gigante", 330, 320),
    ("Shambling Mound", "Arbusto Errante", 270, 23),
    ("Arcanaloth", "Arcanaloth", 313, 311),
    ("Mage", "Arcano", 347, 341),
    ("Weasel", "Arminho", 340, 320),
    ("Giant Weasel", "Arminho Gigante", 329, 320),
    ("Orca", "Baleia Assassina", 331, 321),
    ("Sahuagin Baron", "Barão Sahuagin", 264, 273),
    ("Scout", "Batedor", 349, 343),
    ("Giant Fire Beetle", "Besouro de Fogo Gigante", 325, 321),
    ("Giant Goat", "Bode Gigante", 326, 322),
    ("Night Hag", "Bruxa da Noite", 178, 29),
    ("Sea Hag", "Bruxa do Mar", 179, 30),
    ("Bugbear Chief", "Bugbear Comandante", 33, 33),
    ("Invisible Stalker", "Caçador Invisível", 192, 35),
    ("Hell Hound", "Cão Infernal", 182, 37),
    ("Giant Crab", "Caranguejo Gigante", 324, 323),
    ("Warhorse", "Cavalo de Guerra", 340, 324),
    ("Riding Horse", "Cavalo de Montaria", 336, 324),
    ("Sea Horse", "Cavalo Marinho", 337, 324),
    ("Giant Sea Horse", "Cavalo Marinho Gigante", 328, 324),
    ("Githyanki Knight", "Cavaleiro Githyanki", 160, 167),
    ("Giant Centipede", "Centopeia Gigante", 323, 324),
    ("Jackal", "Chacal", 331, 325),
    ("Chasme", "Chasme", 57, 55),
    ("Goblin Boss", "Chefe Goblin", 166, 173),
    ("Giant Constrictor Snake", "Cobra Constritora Gigante", 324, 325),
    ("Orc War Chief", "Comandante de Guerra Orc", 246, 253),
    ("Owl", "Coruja", 333, 325),
    ("Giant Owl", "Coruja Gigante", 327, 326),
    ("Raven", "Corvo", 335, 326),
    ("Giant Crocodile", "Crocodilo Gigante", 320, 326),
    ("Vampire Spawn", "Cria Vampírica", 298, 299),
    ("Gelatinous Cube", "Cubo Gelatinoso", 242, 214),
    ("Dao", "Dao", 143, 153),
    ("Shadow Demon", "Demônio das Sombras", 64, 62),
    ("Intellect Devourer", "Devorador de Intelecto", 191, 64),
    ("Mind Flayer", "Devorador de Mentes", 222, 66),
    ("Mind Flayer Arcanist", "Devorador de Mentes Arcanista", 222, 66),
    ("Bearded Devil", "Diabo Barbado", 70, 71),
    ("Chain Devil", "Diabo das Correntes", 72, 73),
    ("Horned Devil", "Diabo de Chifres", 74, 75),
    ("Ice Devil", "Diabo do Gelo", 75, 76),
    ("Spined Devil", "Diabo dos Espinhos", 78, 79),
    ("Bone Devil", "Diabo dos Ossos", 71, 72),
    ("Imp", "Diabrete", 76, 77),
    ("Shadow Dragon", "Dragão das Sombras", 84, 84),
    ("Adult Blue Dragon", "Dragão Azul Adulto", 91, 87),
    ("Ancient Blue Dragon", "Dragão Azul Ancião", 90, 86),
    ("Blue Dragon Wyrmling", "Dragão Azul Filhote", 91, 87),
    ("Young Blue Dragon", "Dragão Azul Jovem", 91, 87),
    ("Adult White Dragon", "Dragão Branco Adulto", 101, 90),
    ("Ancient White Dragon", "Dragão Branco Ancião", 100, 89),
    ("White Dragon Wyrmling", "Dragão Branco Filhote", 102, 90),
    ("Young White Dragon", "Dragão Branco Jovem", 101, 90),
    ("Adult Bronze Dragon", "Dragão de Bronze Adulto", 108, 104),
    ("Ancient Bronze Dragon", "Dragão de Bronze Ancião", 107, 103),
    ("Bronze Dragon Wyrmling", "Dragão de Bronze Filhote", 109, 105),
    ("Young Bronze Dragon", "Dragão de Bronze Jovem", 108, 104),
    ("Adult Copper Dragon", "Dragão de Cobre Adulto", 111, 107),
    ("Ancient Copper Dragon", "Dragão de Cobre Ancião", 110, 106),
    ("Copper Dragon Wyrmling", "Dragão de Cobre Filhote", 111, 108),
    ("Young Copper Dragon", "Dragão de Cobre Jovem", 111, 107),
    ("Adult Brass Dragon", "Dragão de Latão Adulto", 105, 110),
    ("Ancient Brass Dragon", "Dragão de Latão Ancião", 104, 109),
    ("Brass Dragon Wyrmling", "Dragão de Latão Filhote", 106, 111),
    ("Young Brass Dragon", "Dragão de Latão Jovem", 105, 110),
    ("Adult Gold Dragon", "Dragão de Ouro Adulto", 114, 113),
    ("Ancient Gold Dragon", "Dragão de Ouro Ancião", 113, 112),
    ("Gold Dragon Wyrmling", "Dragão de Ouro Filhote", 115, 114),
    ("Young Gold Dragon", "Dragão de Ouro Jovem", 115, 113),
    ("Adult Silver Dragon", "Dragão de Prata Adulto", 117, 116),
    ("Ancient Silver Dragon", "Dragão de Prata Ancião", 116, 115),
    ("Silver Dragon Wyrmling", "Dragão de Prata Filhote", 118, 117),
    ("Young Silver Dragon", "Dragão de Prata Jovem", 118, 117),
    ("Adult Black Dragon", "Dragão Negro Adulto", 88, 93),
    ("Ancient Black Dragon", "Dragão Negro Ancião", 87, 92),
    ("Black Dragon Wyrmling", "Dragão Negro Filhote", 88, 94),
    ("Young Black Dragon", "Dragão Negro Jovem", 88, 94),
    ("Adult Green Dragon", "Dragão Verde Adulto", 94, 96),
    ("Ancient Green Dragon", "Dragão Verde Ancião", 93, 95),
    ("Green Dragon Wyrmling", "Dragão Verde Filhote", 95, 97),
    ("Young Green Dragon", "Dragão Verde Jovem", 94, 97),
    ("Adult Red Dragon", "Dragão Vermelho Adulto", 98, 100),
    ("Ancient Red Dragon", "Dragão Vermelho Ancião", 97, 99),
    ("Red Dragon Wyrmling", "Dragão Vermelho Filhote", 98, 100),
    ("Young Red Dragon", "Dragão Vermelho Jovem", 98, 100),
    ("Dracolich", "Dracolich", 83, 83),
    ("Shadow Dragon", "Dragão das Sombras", 84, 84),
    ("Faerie Dragon", "Dragão-Fada", 133, 118),
    ("Drow", "Drow", 128, 128),
    ("Duergar", "Duergar", 122, 119),
    ("Fire Elemental", "Elemental do Fogo", 125, 125),
    ("Air Elemental", "Elemental do Ar", 124, 125),
    ("Water Elemental", "Elemental da Água", 125, 124),
    ("Earth Elemental", "Elemental da Terra", 124, 124),
    ("Swarm of Ravens", "Enxame de Corvos", 339, 327),
    ("Swarm of Insects", "Enxame de Insetos", 338, 327),
    ("Swarm of Bats", "Enxame de Morcegos", 337, 327),
    ("Swarm of Quippers", "Enxame de Piranhas", 338, 328),
    ("Swarm of Rats", "Enxame de Ratos", 339, 328),
    ("Erinyes", "Erínia", 73, 74),
    ("Giant Scorpion", "Escorpião Gigante", 337, 329),
    ("Scarecrow", "Espantalho", 268, 135),
    ("Spectator", "Espectador", 30, 247),
    ("Specter", "Espectro", 279, 136),
    ("Needle Blight", "Espeto Infectado", 32, 195),
    ("Spy", "Espião", 349, 345),
    ("Gas Spore", "Esporo de Gás", 138, 147),
    ("Skeleton", "Esqueleto", 272, 137),
    ("Minotaur Skeleton", "Esqueleto de Minotauro", 273, 138),
    ("Roper", "Estrangulador", 261, 139),
    ("Hawk", "Falcão", 330, 329),
    ("Blood Hawk", "Falcão de Sangue", 319, 329),
    ("Cult Fanatic", "Fanático do Culto", 345, 346),
    ("Flumph", "Flumph", 135, 143),
    ("Will-o'-Wisp", "Fogo-Fátuo", 301, 144),
    ("Violet Fungus", "Fungo Violeta", 138, 147),
    ("Berserker", "Furioso", 344, 346),
    ("Twig Blight", "Galho Infectado", 32, 195),
    ("Aarakocra", "Aarakocra", 12, 12),
    ("Aboleth", "Abolete", 13, 14),
    ("Acolyte", "Acólito", 342, 341),
    ("Air Elemental", "Elemental do Ar", 124, 125),
    ("Allosaurus", "Alossauro", 79, 80),
    ("Ankheg", "Ankheg", 21, 20),
    ("Ankylosaurus", "Anquilossauro", 79, 80),
    ("Animated Armor", "Armadura Animada", 19, 241),
    ("Archmage", "Arquimago", 342, 341),
    ("Assassin", "Assassino", 343, 342),
    ("Awakened Shrub", "Arbusto Desperto", 317, 320),
    ("Awakened Tree", "Árvore Desperta", 317, 320),
    ("Axe Beak", "Bico de Machado", 317, 321),
    ("Azer", "Azer", 22, 24),
    ("Baboon", "Babuíno", 318, 321),
    ("Badger", "Texugo", 318, 337),
    ("Balor", "Balor", 55, 53),
    ("Bandit", "Bandido", 343, 343),
    ("Bandit Captain", "Capitão dos Bandidos", 344, 343),
    ("Banshee", "Banshee", 23, 25),
    ("Barbed Devil", "Diabo Farpado", 70, 71),
    ("Barlgura", "Barlgura", 56, 54),
    ("Basilisk", "Basilisco", 24, 26),
    ("Behir", "Behir", 25, 27),
    ("Black Bear", "Urso Negro", 318, 339),
    ("Black Dragon Wyrmling", "Dragão Negro Filhote", 88, 94),
    ("Black Pudding", "Pudim Negro", 241, 216),
    ("Blink Dog", "Cão Teleportador", 318, 322),
    ("Blood Hawk", "Falcão de Sangue", 319, 329),
    ("Boar", "Javali", 319, 331),
    ("Blue Slaad", "Slaad Azul", 276, 279),
    ("Bone Naga", "Naga dos Ossos", 233, 238),
    ("Camel", "Camelo", 320, 323),
    ("Carrion Crawler", "Verme da Carniça", 37, 300),
    ("Cat", "Gato", 320, 329),
    ("Cave Bear", "Urso das Cavernas", 334, 339),
    ("Centaur", "Centauro", 38, 41),
    ("Chimera", "Quimera", 39, 267),
    ("Chuul", "Chuul", 40, 42),
    ("Cloaker", "Manto Negro", 41, 219),
    ("Cockatrice", "Cocatriz", 42, 44),
    ("Clay Golem", "Golem de Barro", 168, 175),
    ("Commoner", "Plebeu", 345, 348),
    ("Constrictor Snake", "Cobra Constritora", 320, 325),
    ("Couatl", "Couatl", 43, 45),
    ("Crab", "Caranguejo", 320, 323),
    ("Crawling Claw", "Garra Rastejante", 44, 150),
    ("Crocodile", "Crocodilo", 320, 326),
    ("Cult Fanatic", "Fanático do Culto", 345, 346),
    ("Cultist", "Cultista", 345, 344),
    ("Cyclops", "Ciclope", 45, 43),
    ("Death Knight", "Cavaleiro da Morte", 47, 39),
    ("Death Dog", "Cão da Morte", 321, 322),
    ("Death Slaad", "Slaad da Morte", 278, 281),
    ("Death Tyrant", "Tirano da Morte", 29, 246),
    ("Deva", "Deva", 16, 17),
    ("Deep Gnome (Svirfneblin)", "Gnomo das Profundezas (Svirfneblin)", 164, 171),
    ("Deer", "Veado", 321, 340),
    ("Dire Wolf", "Lobo Atroz", 321, 332),
    ("Displacer Beast", "Pantera Deslocadora", 81, 256),
    ("Doppelganger", "Duplo", 82, 120),
    ("Djinni", "Djinni", 144, 154),
    ("Dragon Turtle", "Tartaruga-Dragão", 119, 288),
    ("Dretch", "Dretch", 57, 55),
    ("Drow Elite Warrior", "Drow Guerreiro de Elite", 128, 129),
    ("Drow Mage", "Drow Arcano", 129, 128),
    ("Drow Priestess of Lolth", "Drow Sacerdotisa de Lolth", 129, 129),
    ("Druid", "Druida", 346, 345),
    ("Dryad", "Dríade", 121, 117),
    ("Duodrone", "Bidrone", 225, 232),
    ("Duergar", "Duergar", 122, 119),
    ("Dust Mephit", "Mephit da Poeira", 215, 223),
    ("Eagle", "Águia", 322, 317),
    ("Efreeti", "Efreeti", 145, 155),
    ("Earth Elemental", "Elemental da Terra", 124, 124),
    ("Elephant", "Elefante", 322, 326),
    ("Elk", "Alce", 322, 318),
    ("Empyrean", "Empírico", 130, 130),
    ("Erinyes", "Erínia", 73, 74),
    ("Ettercap", "Ettercap", 131, 140),
    ("Ettin", "Ettin", 132, 141),
    ("Faerie Dragon", "Dragão-Fada", 133, 118),
    ("Fire Elemental", "Elemental do Fogo", 125, 125),
    ("Fire Giant", "Gigante do Fogo", 154, 164),
    ("Fire Snake", "Serpente de Fogo", 265, 274),
    ("Flameskull", "Caveira Flamejante", 134, 40),
    ("Flesh Golem", "Golem de Carne", 169, 176),
    ("Flying Snake", "Cobra Voadora", 322, 325),
    ("Flying Sword", "Espada Voadora", 20, 242),
    ("Fomorian", "Fomori", 136, 145),
    ("Frog", "Sapo", 322, 336),
    ("Frost Giant", "Gigante do Gelo", 155, 164),
    ("Galeb Duhr", "Galeb Duhr", 139, 148),
    ("Gargoyle", "Gárgula", 140, 149),
    ("Ghost", "Fantasma", 147, 142),
    ("Ghoul", "Carniçal", 148, 38),
    ("Goblin", "Goblin", 166, 173),
    ("Green Hag", "Bruxa Verde", 177, 31),
    ("Gynosphinx", "Ginoesfinge", 282, 134),
    ("Hydra", "Hidra", 190, 185),
    ("Kuo-toa Archpriest", "Arcebispo Kuo-Toa", 200, 203),
    ("Kuo-toa Whip", "Açoitador Kuo-Toa", 200, 203),
    ("Lamia", "Lâmia", 201, 204),
    ("Lich", "Lich", 202, 211),
    ("Mimic", "Mímico", 220, 229),
    ("Minotaur", "Minotauro", 223, 230),
    ("Ogre", "Ogro", 237, 248),
    ("Oni", "Oni", 239, 250),
    ("Pixie", "Pixie", 253, 261),
    ("Quasit", "Quasit", 63, 61),
    ("Rakshasa", "Rakshasa", 257, 268),
    ("Shadow", "Sombra", 269, 282),
    ("Tarrasque", "Tarrasque", 286, 286),
    ("Unicorn", "Unicórnio", 294, 294),
    ("Vampire", "Vampiro", 297, 298),
    ("Vrock", "Vrock", 64, 62),
    ("Xorn", "Xorn", 304, 303),
    ("Yeti", "Yeti", 305, 304),
]


def unique_index_pairs():
    pairs_by_english_name = {}
    for pair in INDEX_PAIRS:
        previous = pairs_by_english_name.get(pair[0])
        if previous is not None and previous != pair:
            raise ValueError(f"Mapeamentos conflitantes para {pair[0]}")
        pairs_by_english_name[pair[0]] = pair
    return list(pairs_by_english_name.values())


def import_pairs() -> int:
    updated = 0
    with pyodbc.connect(get_connection_string(), timeout=10) as connection:
        cursor = connection.cursor()
        cursor.execute(
            """
            ALTER TABLE dbo.MonsterCatalog
                ALTER COLUMN CreatureType NVARCHAR(100) NULL;
            ALTER TABLE dbo.MonsterCatalog
                ALTER COLUMN ChallengeRating DECIMAL(6,3) NULL;
            ALTER TABLE dbo.MonsterCatalog
                ALTER COLUMN Experience INT NULL;
            """
        )
        pairs = unique_index_pairs()
        for name_en, name_pt, page_en, page_pt in pairs:
            cursor.execute(
                """
                UPDATE dbo.MonsterCatalog
                SET NamePortuguese = ?, PageEnglish = ?, PagePortuguese = ?
                WHERE SourceKey = 'SRD 5.1' AND NameEnglish = ?
                """,
                (name_pt, page_en, page_pt, name_en),
            )
            if cursor.rowcount:
                updated += 1
            else:
                slug = re.sub(r"[^a-z0-9]+", "-", name_en.lower()).strip("-")
                values = (name_pt, page_en, page_pt, slug)
                cursor.execute(
                    """
                    UPDATE dbo.MonsterCatalog
                    SET NamePortuguese = ?, PageEnglish = ?, PagePortuguese = ?
                    WHERE SourceKey = 'User index' AND SourceSlug = ?
                    """,
                    values,
                )
                if cursor.rowcount == 0:
                    cursor.execute(
                        """
                        INSERT INTO dbo.MonsterCatalog (
                            SourceKey, SourceSlug, NameEnglish, NamePortuguese,
                            CreatureType, ChallengeRating, Experience,
                            PageEnglish, PagePortuguese, SourceUrl
                        ) VALUES (?, ?, ?, ?, NULL, NULL, NULL, ?, ?, ?)
                        """,
                        (
                            "User index",
                            slug,
                            name_en,
                            name_pt,
                            page_en,
                            page_pt,
                            "Index compiled by the user",
                        ),
                    )
                updated += 1
        connection.commit()
    return updated


if __name__ == "__main__":
    print(f"{import_pairs()} pares importados/atualizados.")
