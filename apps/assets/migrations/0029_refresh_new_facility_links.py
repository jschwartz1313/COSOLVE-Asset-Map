from django.db import migrations


def refresh_facility_links(apps, schema_editor):
    Asset = apps.get_model("assets", "Asset")
    AssetHistory = apps.get_model("assets", "HistoricalAsset")
    Source = apps.get_model("sources", "Source")
    SourceHistory = apps.get_model("sources", "HistoricalSource")
    alias = schema_editor.connection.alias

    replacements = (
        (
            {"slug": "university-of-virginia-morven-sustainability-lab", "state": "VA",
             "visibility": "public", "contact_url": "https://morven.virginia.edu/research",
             "test_source_url": "https://morven.virginia.edu/research"},
            "https://morven.virginia.edu/research",
            "https://morven.virginia.edu/contact-us",
            "Morven staff and public research inquiry contact",
        ),
        (
            {"slug": "oh-ohio-state-molly-caren-agricultural-center-uas-test-site",
             "state": "OH", "visibility": "internal", "benchmark_starter": True},
            "https://fsr.osu.edu/sites/fsr/files/imce/FSR_Exhibitor%20Information%20Guide_v4-final.pdf",
            "https://fsr.osu.edu/about",
            "Ohio State Farm Science Review and agricultural center address",
        ),
    )
    for identity, old, new, title in replacements:
        asset = Asset.objects.using(alias).filter(
            **identity, status="source-backed", reviewed_at__isnull=True,
            review_assignee__isnull=True, last_verified_at__isnull=True,
        ).first()
        if not asset or AssetHistory.objects.using(alias).filter(
            id=asset.pk, history_user__isnull=False,
        ).exists():
            continue
        source = Source.objects.using(alias).filter(
            asset_id=asset.pk, url=old, is_public=True, verification_status="unreviewed",
            link_review_status="automatic",
        ).first()
        if not source or SourceHistory.objects.using(alias).filter(
            asset_id=asset.pk, url__in=(old, new), history_user__isnull=False,
        ).exists() or Source.objects.using(alias).filter(asset_id=asset.pk, url=new).exists():
            continue
        Source.objects.using(alias).filter(pk=source.pk).update(
            url=new, title=title, last_checked_at=None, http_status=None, check_error="",
        )
        if asset.state == "VA":
            intro = asset.overview.partition("\n\n")[0]
            Asset.objects.using(alias).filter(pk=asset.pk).update(
                contact_url=new, test_source_url=new, contact_email="ktg9d@virginia.edu",
                contact_text=(
                    "Contact Taylor Goff, Morven's operations and outreach manager, to discuss project fit."
                ),
                test_access=(
                    "Contact Morven's operations and outreach team. Confirm collaboration, site access and flight approval."
                ),
                overview=(
                    intro + "\n\nContact Morven's operations and outreach team about site access "
                    "and a potential UVA collaboration. Confirm research and aircraft permissions "
                    "separately before planning fieldwork. This is not a walk-in flight range."
                ),
            )


class Migration(migrations.Migration):
    dependencies = [
        ("assets", "0028_company_record_type"),
        ("sources", "0004_alter_historicalsource_url_alter_source_url"),
    ]
    # A preceding rolling deploy may already have seeded the original URLs.
    operations = [migrations.RunPython(refresh_facility_links, migrations.RunPython.noop)]
