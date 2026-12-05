import re

import pyodbc

from main import get_connection_string


INDEX_PAIRS = [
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
        for name_en, name_pt, page_en, page_pt in INDEX_PAIRS:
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
