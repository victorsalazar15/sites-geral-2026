from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0021_cookiedatabasesnapshot"),
    ]

    operations = [
        migrations.AddField(
            model_name="cookiecapture",
            name="profile",
            field=models.CharField(
                default="Default",
                max_length=100,
                verbose_name="Perfil do navegador",
            ),
        ),
        migrations.AlterUniqueTogether(
            name="cookiecapture",
            unique_together={("device", "domain", "browser", "profile")},
        ),
    ]
