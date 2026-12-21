
from alnicko_reports.alnicko_report_builder import AlnickoReportBuilder
from alnicko_reports.canyond_dev_report_builder import CanyondDevReportBuilder
# report builder implemetation lives in a separate file
class AlnickoReportBuilderFactory:
    report_types = {
        "alnicko_report": AlnickoReportBuilder
        "canyond_dev_report": CanyondDevReportBuilder
        # And a single builder instance for each report type
    }
    def create_report_builder(report_type, """other args for construtor that may be needed"""):
        report_builder_class = AlnickoReportBuilderFactory.report_types.get(report_type)
        if report_builder_class is None:
            raise ValueError(f"Unknown report type: {report_type}")
        return report_builder_class()  # Pass any necessary arguments to the constructor