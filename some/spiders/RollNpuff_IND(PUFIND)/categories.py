import scrapy

from ...items import CategoryItem


class RollNPuffCategoriesSpider(scrapy.Spider):

    name = "rollnpuff_cat"

    allowed_domains = ["therollnpuff.com"]
    start_urls = ["https://www.therollnpuff.com/"]

    # ------------------------------------------------------
    # SITE DETAILS
    # ------------------------------------------------------

    site_code = "PUFFIND"
    category_table = "PUFFIND_Categories"

    # ------------------------------------------------------
    # RECURSIVE SUBCATEGORY EXTRACTION
    # ------------------------------------------------------

    def extract_subcategories(self, parent_li, response, level=2):

        subcategories = []
        seen = set()

        # Find only direct child menu items
        child_items = parent_li.xpath('./ul[contains(@class, "subLinks")]/li')

        for child_li in child_items:

            name = child_li.xpath("normalize-space(./a[1])").get()

            url = child_li.xpath("./a[1]/@href").get()

            if not name:  # or not url:
                continue

            name = name.strip()
            url = response.urljoin(url.strip())

            # Skip placeholder links
            if url.endswith("#") or "/collections/" not in url.lower():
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

            # Recursively extract next level
            nested_categories = self.extract_subcategories(
                child_li,
                response,
                level + 1,
            )

            if level == 2:

                category = {
                    "sub_category_name": name,
                    "sub_category_url": url,
                    "sub_category_level": level,
                    "sub_subcategories": nested_categories,
                }

            else:

                category = {
                    "sub_sub_category_name": name,
                    "sub_sub_category_url": url,
                    "sub_sub_category_level": level,
                    "sub_subcategories": nested_categories,
                }

            subcategories.append(category)

        return subcategories

    # ------------------------------------------------------
    # MAIN PARSE
    # ------------------------------------------------------

    def parse(self, response):

        print("\n############################################")
        print("THE ROLL N PUFF CATEGORY SPIDER")
        print("STATUS:", response.status)
        print("URL:", response.url)
        print("############################################\n")

        seen_categories = set()

        # Find Shop By Category menu
        menu = response.xpath(
            '//li[contains(concat(" ", normalize-space(@class), " "), " parent ") '
            'and contains(concat(" ", normalize-space(@class), " "), " dropdown ")]'
            '[./a[contains(normalize-space(.), "Shop By Category")]]'
        )

        print(
            "MAIN MENU FOUND:",
            len(menu),
            flush=True,
        )

        if not menu:

            print(
                "ERROR: Shop By Category menu not found.",
                flush=True,
            )

            return

        # Level 1 categories
        main_categories = menu.xpath('./ul[contains(@class, "dropdown")]/li')

        print(
            "TOTAL TOP-LEVEL CATEGORIES:",
            len(main_categories),
            flush=True,
        )

        for main_li in main_categories:

            main_name = main_li.xpath("normalize-space(./a[1])").get()

            main_url = main_li.xpath("./a[1]/@href").get()

            if not main_name:  # or not main_url:
                continue

            main_name = main_name.strip()
            main_url = response.urljoin(main_url.strip())

            # Ignore placeholder links
            # if main_url.endswith("#") or "/collections/" not in main_url.lower():

            #     print(
            #         "SKIPPING NON-CATEGORY:",
            #         main_name,
            #         flush=True,
            #     )

            #     continue

            key = (main_name.lower(), main_url)

            if key in seen_categories:
                continue

            seen_categories.add(key)

            print("\nMAIN CATEGORY:", main_name)
            print("URL:", main_url)

            # Extract level 2 and level 3
            subcategories = self.extract_subcategories(
                main_li,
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
