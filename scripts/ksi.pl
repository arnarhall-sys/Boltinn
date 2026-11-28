#!/usr/bin/perl
# Boltinn – sækir íslensku mótin úr vefþjónustu KSÍ og skrifar data/isl.js
use strict; use warnings; use utf8;
use JSON::PP; use POSIX qw(strftime);
my $dir = shift or die "usage: ksi.pl <datadir>\n";
my $URL = 'https://www2.ksi.is/vefthjonustur/mot.asmx';
my $NS  = 'http://www2.ksi.is/vefthjonustur/mot/';
my $calls = 0;

sub soap {
  my ($action, $body) = @_;
  $calls++;
  my $env = qq{<?xml version="1.0" encoding="utf-8"?><soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/" xmlns:tns="$NS"><soap:Body>$body</soap:Body></soap:Envelope>};
  my $tmp = "$dir/.req.xml"; open(my $f, '>:raw', $tmp) or return ''; print $f $env; close $f;
  my $out = `curl -s --max-time 25 -H 'Content-Type: text/xml; charset=utf-8' -H 'SOAPAction: "$NS$action"' --data-binary \@'$tmp' '$URL'`;
  unlink $tmp;
  utf8::decode($out);
  return $out // '';
}
sub items {   # skilar lista af hash fyrir hvert <$tag>...</$tag>
  my ($xml, $tag) = @_; my @r;
  while ($xml =~ m{<$tag>(.*?)</$tag>}gs) {
    my $inner = $1; my %h;
    while ($inner =~ m{<(\w+)>([^<]*)</\1>}g) { my ($k,$v)=($1,$2); $v =~ s/&amp;/&/g; $v =~ s/&lt;/</g; $v =~ s/&gt;/>/g; $v =~ s/&quot;/"/g; $v =~ s/&#39;|&apos;/'/g; $h{$k}=$v }
    push @r, \%h;
  }
  return @r;
}
sub num { my $v = shift; return (defined $v && $v =~ /^-?\d+$/) ? $v+0 : undef }

my %COMPS = (
  'isl.1'    => qr/^Besta deild karla/i,
  'isl.w1'   => qr/^Besta deild kvenna/i,
  'isl.2'    => qr/^Lengjudeild karla/i,
  'isl.w2'   => qr/^Lengjudeild kvenna/i,
  'isl.cup'  => qr/^Mjólkurbikar karla/i,
  'isl.wcup' => qr/^Mjólkurbikar kvenna/i,
  'isl.lcup' => qr/^Lengjubikar karla.*A deild|^Lengjubikar karla$/i,
);

# 1) Finna mótanúmer: leikir meistaraflokka nokkurra félaga, frá ársbyrjun í fyrra til loka næsta árs
my @y = localtime; my $year = $y[5] + 1900;
my ($from, $to) = (($year-1).'-01-01T00:00:00', ($year+1).'-12-31T23:59:59');
my @clubs = (200,101,103,107,108,110,112,203,210,220,221,240,270,301,601,603,109,111,170,104,226);
my %mots;   # nr => {name, maxdate}
for my $club (@clubs) {
  for my $kyn (1, 2) {
    my $x = soap('FelogLeikir', "<tns:FelogLeikir><tns:FelagNumer>$club</tns:FelagNumer><tns:VollurNumer>0</tns:VollurNumer><tns:FlokkurNumer>1</tns:FlokkurNumer><tns:Kyn>$kyn</tns:Kyn><tns:DagsFra>$from</tns:DagsFra><tns:DagsTil>$to</tns:DagsTil></tns:FelogLeikir>");
    for my $g (items($x, 'FelogLeikir')) {
      next unless $g->{MotNumer} && $g->{MotNafn};
      my $m = $mots{$g->{MotNumer}} //= { name => $g->{MotNafn}, maxdate => '' };
      $m->{maxdate} = $g->{LeikDagur} if ($g->{LeikDagur}//'') gt $m->{maxdate};
    }
  }
}

# Greining ef ekkert fannst
if (!%mots) {
  open(my $dbg, '>:utf8', "$dir/ksi-debug.txt");
  my $ff = "<tns:DagsFra>$from</tns:DagsFra><tns:DagsTil>$to</tns:DagsTil>";
  for my $t (['Flokkur','<tns:Flokkur />'],
             ['FelogLeikir', "<tns:FelogLeikir><tns:FelagNumer>200</tns:FelagNumer><tns:VollurNumer>0</tns:VollurNumer><tns:FlokkurNumer>1</tns:FlokkurNumer><tns:Kyn>1</tns:Kyn>$ff</tns:FelogLeikir>"],
             ['FelogLeikir', "<tns:FelogLeikir><tns:FelagNumer>200</tns:FelagNumer><tns:FlokkurNumer>1</tns:FlokkurNumer>$ff</tns:FelogLeikir>"],
             ['FelogLeikir', "<tns:FelogLeikir><tns:FelagNumer>200</tns:FelagNumer><tns:VollurNumer></tns:VollurNumer><tns:FlokkurNumer>1</tns:FlokkurNumer><tns:Kyn></tns:Kyn>$ff</tns:FelogLeikir>"],
             ['MotAflog', '<tns:MotAflog><tns:FlokkurNumer>1</tns:FlokkurNumer></tns:MotAflog>']) {
    my $r = soap($t->[0], $t->[1]);
    print $dbg "=== $t->[0] $t->[1]\n", substr($r, 0, 3000), "\n\n";
  }
  my $raw = `curl -s -i --max-time 20 '$URL?WSDL' | head -c 1500`; utf8::decode($raw);
  print $dbg "=== WSDL\n$raw\n"; close $dbg;
}

# 2) Fyrir hverja keppni: nýjasta tímabilið
my %out = (updated => strftime('%d.%m.%Y %H:%M', localtime), comps => {}, matches => [], events => {}, players => {}, discovered => [ map { { nr => $_+0, name => $mots{$_}{name} } } sort keys %mots ]);
my $today = strftime('%Y-%m-%d', localtime);
for my $id (sort keys %COMPS) {
  my @cand = grep { $mots{$_}{name} =~ $COMPS{$id} } keys %mots;
  next unless @cand;
  my $maxy = (sort map { substr($mots{$_}{maxdate},0,4) } @cand)[-1];
  @cand = sort { $a <=> $b } grep { substr($mots{$_}{maxdate},0,4) eq $maxy } @cand;
  my $comp = { season => $maxy, tables => [], matches => [], scorers => [], cards => [] };
  for my $nr (@cand) {
    my $mname = $mots{$nr}{name};
    my @st = items(soap('MotStada', "<tns:MotStada><tns:MotNumer>$nr</tns:MotNumer></tns:MotStada>"), 'MotStada');
    my $pos = 0;
    push @{$comp->{tables}}, { name => $mname, rows => [ map { { pos => ++$pos, id => num($_->{FelagNumer}), team => $_->{FelagNafn}, p => num($_->{LeikirAlls}), w => num($_->{LeikirUnnir}), d => num($_->{LeikirJafnt}), l => num($_->{LeikirTap}), gf => num($_->{MorkSkorud}), ga => num($_->{MorkFenginASig}), gd => num($_->{MorkMisMunur}), pts => num($_->{Stig}) } } @st ] } if @st;
    for my $g (items(soap('MotLeikir', "<tns:MotLeikir><tns:MotNumer>$nr</tns:MotNumer></tns:MotLeikir>"), 'MotLeikur')) {
      my $played = defined num($g->{UrslitHeima}) && ($g->{LeikDagur}//'9') le strftime('%Y-%m-%dT%H:%M:%S', localtime);
      my $m = { id => num($g->{LeikurNumer}), date => $g->{LeikDagur}, round => num($g->{UmferdNumer}), home => $g->{FelagHeimaNafn}, away => $g->{FelagUtiNafn}, hid => num($g->{FelagHeimaNumer}), aid => num($g->{FelagUtiNumer}),
                hs => $played ? num($g->{UrslitHeima}) : undef, as => $played ? num($g->{UrslitUti}) : undef, ht => (defined num($g->{StadaFyrriHalfleikHeima}) ? num($g->{StadaFyrriHalfleikHeima}).'-'.num($g->{StadaFyrriHalfleikUti}) : undef),
                venue => $g->{VollurNafn}, att => num($g->{Ahorfendur}), comp => $mname, lg => $id, report => $g->{SkyrslaStada} };
      push @{$comp->{matches}}, $m; push @{$out{matches}}, $m;
    }
    push @{$comp->{scorers}}, map { { name => $_->{LeikmadurNafn}, team => $_->{FelagNafn}, goals => num($_->{Mork}), pens => num($_->{Viti}), games => num($_->{Leikir}) } }
      items(soap('MotMarkahaestu', "<tns:MotMarkahaestu><tns:MotNumer>$nr</tns:MotNumer></tns:MotMarkahaestu>"), 'MotMarkahaestu');
    push @{$comp->{cards}}, map { { name => $_->{LeikmadurNafn}, team => $_->{FelagNafn}, red => num($_->{Fjoldi}) } }
      items(soap('MotSpjoldRaud', "<tns:MotSpjoldRaud><tns:MotNumer>$nr</tns:MotNumer></tns:MotSpjoldRaud>"), 'MotSpjold');
  }
  my @sc = sort { ($b->{goals}//0) <=> ($a->{goals}//0) } @{$comp->{scorers}}; splice(@sc, 30) if @sc > 30; $comp->{scorers} = \@sc;
  $out{comps}{$id} = $comp;
}

# 3) Atburðir og leikmenn fyrir leiki síðustu 10 daga og næstu 2 daga (hámark 60 leikir)
my ($lo, $hi) = (strftime('%Y-%m-%d', localtime(time - 10*86400)), strftime('%Y-%m-%d', localtime(time + 2*86400)));
my @near = grep { $_->{id} && $_->{date} && substr($_->{date},0,10) ge $lo && substr($_->{date},0,10) le $hi } @{$out{matches}};
@near = (sort { $b->{date} cmp $a->{date} } @near)[0 .. ($#near < 59 ? $#near : 59)] if @near;
for my $m (@near) {
  my $nr = $m->{id};
  my @pl = items(soap('LeikurLeikmenn', "<tns:LeikurLeikmenn><tns:LeikurNumer>$nr</tns:LeikurNumer></tns:LeikurLeikmenn>"), 'LeikurLeikmenn');
  $out{players}{$nr} = [ map { { name => $_->{LeikmadurNafn}, club => num($_->{FelagNumer}), shirt => $_->{TreyjuNumer}, role => $_->{StadaNafn}, roleNr => num($_->{StadaNumer}) } } @pl ] if @pl;
  next unless defined $m->{hs};
  my @ev = items(soap('LeikurAtburdir', "<tns:LeikurAtburdir><tns:LeikurNumer>$nr</tns:LeikurNumer></tns:LeikurAtburdir>"), 'LeikurAtburdir');
  $out{events}{$nr} = [ map { { name => $_->{LeikmadurNafn}, club => num($_->{FelagNumer}), min => $_->{AtburdurMinuta}, type => $_->{AtburdurNafn}, typeNr => num($_->{AtburdurNumer}) } } @ev ] if @ev;
}
$out{calls} = $calls;

my $json = JSON::PP->new->canonical->encode(\%out);
$json =~ s/</\\u003c/g;
open(my $o, '>:utf8', "$dir/isl.js.tmp") or die; print $o "window.ISL_DATA=$json;\n"; close $o;
rename "$dir/isl.js.tmp", "$dir/isl.js";
