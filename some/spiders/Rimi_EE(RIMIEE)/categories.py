import scrapy

from ...items import CategoryItem


class RetalierCategoriesSpider(scrapy.Spider):

    name = "rimiee_cat"

    allowed_domains = ["rimi.ee"]

    start_urls = ["https://www.rimi.ee/epood/api/v1/content/category-tree?locale=ee"]

    # ------------------------------------------------------
    # SITE DETAILS
    # ------------------------------------------------------

    site_code = "RIMIEE"
    category_table = f"{site_code}_Categories"

    custom_settings = {
        "DEFAULT_REQUEST_HEADERS": {
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0",
        }
    }

    # ------------------------------------------------------
    # RECURSIVE SUBCATEGORY EXTRACTION
    # ------------------------------------------------------

    def extract_subcategories(self, parent_categories, level=2):

        subcategories = []
        seen = set()

        for child in parent_categories:

            name = child.get("name")
            url = child.get("url")

            if not name or not url:
                continue

            name = name.strip()
            # url = url.strip()
            url = "https://www.rimi.ee/" + url.strip().lstrip("/")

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

            nested_categories = self.extract_subcategories(
                child.get("descendants", []),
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
        print("RIMI ESTONIA CATEGORY SPIDER")
        print("STATUS:", response.status)
        print("URL:", response.url)
        print("############################################\n")

        data = response.json()

        seen_categories = set()

        categories = data.get("categories", [])

        print(
            "TOTAL TOP-LEVEL CATEGORIES:",
            len(categories),
            flush=True,
        )

        for main_category in categories:

            main_name = main_category.get("name")
            main_url = main_category.get("url")

            if not main_name or not main_url:
                continue

            main_name = main_name.strip()
            main_url = response.urljoin(main_url.strip())

            key = (main_name.lower(), main_url)

            if key in seen_categories:
                continue

            seen_categories.add(key)

            print("\nMAIN CATEGORY:", main_name, flush=True)
            print("URL:", main_url, flush=True)

            subcategories = self.extract_subcategories(
                main_category.get("descendants", []),
                level=2,
            )

            print(
                "SUBCATEGORY COUNT:",
                len(subcategories),
                flush=True,
            )
            # exit()

            yield CategoryItem(
                category_name=main_name,
                category_url=main_url,
                parent_id=1,
                category_table=self.category_table,
                category_level=1,
                subcategories=subcategories,
            )
