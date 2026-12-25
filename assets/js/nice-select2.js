/* nice-select2 (shim) — select.nice-select / [data-nice-select] için dropdown
 * jQuery plugin: $.fn.niceSelect2()
 * Orijinal paket arşivde yoktu; aynı sınıflarla yeniden çizildi:
 * .nice-select > .nice-select-value + .nice-select-options > .option(.selected)
 */
(function ($) {
  'use strict';

  function render($self) {
    var select = $self[0];
    var options = $(select).find('option');
    var current = null;

    if (select.selectedIndex === 0 && options.length > 1 && (options.first().attr('value') === '' || options.first().text().trim() === '')) {
      current = null; // placeholder
    } else {
      current = select.selectedIndex;
    }

    var labelHtml = (current === null ? options.first() : options.eq(current)).text();
    var list = '';
    options.each(function (i) {
      var cls = 'option' + (i === current ? ' selected' : '') + (this.disabled ? ' disabled' : '');
      list += '<li class="' + cls + '" data-index="' + i + '">' + $(this).text() + '</li>';
    });

    var $wrap = $self.nextAll('.nice-select').first();
    if (!$wrap.length) {
      $wrap = $('<div class="nice-select"></div>');
      $self.after($wrap);
    }
    $wrap.toggleClass('nice-select-placeholder', current === null);
    $wrap.html('<span class="nice-select-value"></span><ul class="nice-select-options">' + list + '</ul>');
    $wrap.find('.nice-select-value').text(labelHtml);
    $wrap.find('.nice-select-options').on('click', 'li.option', function () {
      var li = $(this);
      if (li.hasClass('disabled')) return;
      select.selectedIndex = parseInt(li.attr('data-index'), 10);
      $wrap.find('li.option').removeClass('selected');
      li.addClass('selected');
      $wrap.find('.nice-select-value').text(li.text());
      $wrap.removeClass('nice-select-placeholder');
      $wrap.removeClass('open');
      $self.trigger('change');
    });
  }

  $.fn.niceSelect2 = function () {
    this.each(function () {
      var $self = $(this);
      if ($self.data('niceSelect2Init')) return;
      $self.data('niceSelect2Init', true).addClass('hide-select');
      render($self);

      var $wrap = $self.nextAll('.nice-select').first();
      $wrap.on('click', function (e) {
        var t = e.target;
        // içine tıklanıldıysa (label ya da option) burası toggle etmesin
        if (t && (t.tagName === 'LI' || (t.closest && t.closest('.nice-select-options')))) return;
        e.preventDefault();
        e.stopPropagation();
        var wasOpen = $wrap.hasClass('open');
        $('.nice-select.open').not($wrap).removeClass('open');
        $wrap.toggleClass('open');
        $wrap.toggleClass('focus', $wrap.hasClass('open'));
        if (wasOpen) return;
        // açıkken dışına tıklanınca kapa
        $(document).one('click', function (ev) {
          if (!$wrap.is(ev.target) && $wrap.has(ev.target).length === 0) {
            $wrap.removeClass('open focus');
          }
        });
      });

      $self.on('change', function () {
        render($self);
      });
    });
    return this;
  };

  // yedek isim — active.js bunu da dener
  $.fn.niceSelect = $.fn.niceSelect2;

  $(function () {
    if ($.fn.niceSelect2) {
      $('select.nice-select, select[data-nice-select]').niceSelect2();
    }
  });
})(jQuery);
