# Copyright 2026 Alpha-Omega Technology GmbH & Co. KG <info@ao-t.de>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl)


def migrate(cr, version):
    """Flag open quotations that were numbered by the quotation sequence.

    Up to 19.0 the module recognised such quotations by comparing the order
    reference with the raw prefix of the ``sale.quotation`` sequence. The
    field ``is_quotation_number`` replaces that check, so open quotations
    created before the upgrade must be flagged with the same rule, otherwise
    they would keep their quotation number on confirmation.
    """
    if not version:
        return
    cr.execute(
        """
        UPDATE sale_order so
           SET is_quotation_number = TRUE
          FROM ir_sequence seq
         WHERE seq.code = 'sale.quotation'
           AND seq.active
           AND (seq.company_id IS NULL OR seq.company_id = so.company_id)
           AND COALESCE(seq.prefix, '') <> ''
           AND so.state IN ('draft', 'sent')
           AND left(so.name, length(seq.prefix)) = seq.prefix
        """
    )
