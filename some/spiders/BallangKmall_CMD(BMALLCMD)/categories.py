import scrapy

from ...items import CategoryItem


class BallangKCategoriesSpider(scrapy.Spider):

    name = "bkmall_cat"

    allowed_domains = ["ballangkmall.com"]
    start_urls = ["https://ballangkmall.com/en/"]

    # ------------------------------------------------------
    # SITE DETAILS
    # ------------------------------------------------------

    site_code = "BMALLCMD"
    category_table = "BMALLCMD_Categories"

    # ------------------------------------------------------
    # RECURSIVE SUBCATEGORY EXTRACTION
    # ------------------------------------------------------

    def extract_subcategories(self, parent_element, response, level=2):

        subcategories = []
        seen = set()

        # Find direct child categories inside mega-menu columns
        child_items = parent_element.xpath(
            './/div[contains(@class, "mega-menu__column")]/a[@href]'
        )

        for child in child_items:

            name = child.xpath("normalize-space(.)").get()

            url = child.xpath("./@href").get()

            if not name or not url:
                continue

            name = name.strip()
            url = response.urljoin(url.strip())

            if "/product-categories/" not in url.lower():
                continue

            key = (name.lower(), url)

            if key in seen:
                continue

            seen.add(key)

            print(
                f"{'  ' * level}LEVEL {level}: {name}",
                flush=True,
            )

            print(
                f"{'  ' * level}URL: {url}",
                flush=True,
            )

            category = {
                "sub_category_name": name,
                "sub_category_url": url,
                "sub_category_level": level,
            }

            subcategories.append(category)

        return subcategories

    # ------------------------------------------------------
    # MAIN PARSE
    # ------------------------------------------------------

    def parse(self, response):

        print("\n############################################")
        print("BALLANG K MALL CATEGORY SPIDER")
        print("STATUS:", response.status)
        print("URL:", response.url)
        print("############################################\n")

        seen_categories = set()

        # --------------------------------------------------
        # SECTION 1: MEGA MENU
        # --------------------------------------------------

        mega_menu_items = response.xpath(
            '//li[contains(concat(" ", normalize-space(@class), " "), '
            '" menu-item-has-children ")]'
            '[.//div[contains(@class, "mega-menu")]]'
        )

        print(
            "MEGA MENU ITEMS FOUND:",
            len(mega_menu_items),
            flush=True,
        )

        for main_li in mega_menu_items:

            main_link = main_li.xpath("./a[@href][1]")

            main_name = main_link.xpath("normalize-space(.//span)").get()

            if not main_name:
                main_name = main_link.xpath("normalize-space(.)").get()

            main_url = main_link.xpath("./@href").get()

            if not main_name or not main_url:
                continue

            main_name = main_name.strip()
            main_url = response.urljoin(main_url.strip())

            if "/product-categories/" not in main_url.lower():
                continue

            key = (main_name.lower(), main_url)

            if key in seen_categories:
                continue

            seen_categories.add(key)

            print("\nMAIN CATEGORY:", main_name)
            print("URL:", main_url)

            # Find only this category's own mega-menu
            mega_menu = main_li.xpath(
                './div[contains(concat(" ", normalize-space(@class), " "), '
                '" mega-menu ")]'
            )

            subcategories = self.extract_subcategories(
                mega_menu,
                response,
                level=2,
            )

            print(
                "SUBCATEGORY COUNT:",
                len(subcategories),
                flush=True,
            )

            yield CategoryItem(
                category_name=main_name,
                category_url=main_url,
                parent_id=1,
                category_table=self.category_table,
                category_level=1,
                subcategories=subcategories,
            )

        # --------------------------------------------------
        # SECTION 2: EXPLORE ALL CATEGORIES
        # --------------------------------------------------

        explore_categories = response.xpath(
            '//div[contains(@class, "categories-dropdown-wrap")]/ul/li'
        )

        print(
            "\nEXPLORE ALL CATEGORIES FOUND:",
            len(explore_categories),
            flush=True,
        )

        for category_li in explore_categories:

            category_link = category_li.xpath("./a[@href][1]")

            category_name = category_link.xpath("normalize-space(.//span)").get()

            if not category_name:
                category_name = category_link.xpath("normalize-space(.)").get()

            category_url = category_link.xpath("./@href").get()

            if not category_name or not category_url:
                continue

            category_name = category_name.strip()
            category_url = response.urljoin(category_url.strip())

            if "/product-categories/" not in category_url.lower():
                continue

            key = (category_name.lower(), category_url)

            if key in seen_categories:
                print(
                    "DUPLICATE CATEGORY SKIPPED:",
                    category_name,
                    flush=True,
                )
                continue

            seen_categories.add(key)

            print("\nMAIN CATEGORY:", category_name)
            print("URL:", category_url)

            yield CategoryItem(
                category_name=category_name,
                category_url=category_url,
                parent_id=1,
                category_table=self.category_table,
                category_level=1,
                subcategories=[],
            )
